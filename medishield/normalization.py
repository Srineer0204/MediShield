"""Bulk clinical validation. All clinical relations are session-local."""

from time import perf_counter

from duckdb import DuckDBPyConnection

from .vocabulary import INGREDIENT_CODES, NUMERIC_UNITS

REASONS = {
    "EXACT_DUPLICATE": "Later copy of an identical source record.",
    "MISSING_REQUIRED_FIELD": "An essential field is absent.",
    "CONFLICTING_PATIENT_ID": "Different patient records share a key.",
    "UNKNOWN_PATIENT": "No retained patient matches the reference.",
    "INVALID_DATE": "Invalid calendar date or timestamp.",
    "REVERSED_DATE_INTERVAL": "End precedes beginning.",
    "INVALID_NUMERIC_VALUE": "Expected a finite numeric result.",
    "INCOMPATIBLE_UNIT": "Unit missing, unsupported or incompatible with test.",
}
DATE_FIELDS = {
    "patients": ("birthdate", "deathdate"),
    "conditions": ("start", "stop"),
    "medications": ("start", "stop"),
    "observations": ("date",),
}

# Validate the entire string before extracting the written date. Never cast to
# TIMESTAMPTZ, which could move the event across a calendar boundary.
MACROS = r"""
CREATE TEMP MACRO clean_field(s) AS CASE
    WHEN lower(trim(s)) NOT IN ('', 'null', 'n/a', 'na') THEN trim(s) END;
CREATE TEMP MACRO calendar_day(s) AS CASE WHEN
    regexp_full_match(s, '[0-9]{4}-[0-9]{2}-[0-9]{2}([T ]([01][0-9]|2[0-3]):[0-5][0-9](:[0-5][0-9](\.[0-9]+)?)?(Z|[+-]([01][0-9]|2[0-3]):?[0-5][0-9])?)?')
    AND left(s, 4) <> '0000' THEN try_cast(left(s, 10) AS DATE) END;
"""


def load_rules(db: DuckDBPyConnection) -> None:
    db.execute(MACROS)
    for name, groups in (("ingredients", INGREDIENT_CODES), ("unit_rules", NUMERIC_UNITS)):
        db.execute(f"CREATE TEMP TABLE {name}(code VARCHAR PRIMARY KEY, label VARCHAR)")
        db.executemany(
            f"INSERT INTO {name} VALUES (?, ?)",
            [(code, label) for label, codes in groups.items() for code in codes.split()],
        )
    db.execute("CREATE TEMP TABLE reasons (reason VARCHAR, explanation VARCHAR)")
    db.executemany("INSERT INTO reasons VALUES (?, ?)", list(REASONS.items()))


def prepare_source(db: DuckDBPyConnection, table: str) -> None:
    """Compare every source field before projecting only needed columns."""
    columns = [c[0] for c in db.execute(f"SELECT * FROM raw_{table} LIMIT 0").description]
    metadata = {"record_number", "source_file"}
    fields = ", ".join(f'"{c}"' for c in columns if c.lower() not in metadata)
    key = "id" if table == "patients" else "patient"
    projection = [f"clean_field({key}) AS patient_key"]
    if table != "patients":
        projection.append("clean_field(code) AS clinical_code")
    for field in DATE_FIELDS[table]:
        value = f'clean_field("{field}")' if field.upper() in columns else "NULL::VARCHAR"
        projection.append(f"{value} AS raw_{field}")
    if table == "medications":
        projection.append("clean_field(description) AS product")
    if table == "observations":
        projection.extend([
            "trim(value) AS result_text",
            "clean_field(units) AS unit",
            "lower(clean_field(type)) AS kind" if "TYPE" in columns else "NULL::VARCHAR AS kind",
            "units IS DISTINCT FROM clean_field(units) AS unit_cleaned",
        ])
    db.execute(f"""
        CREATE TEMP TABLE candidate AS
        SELECT source_file, record_number, {", ".join(projection)},
               record_number <> min(record_number) OVER (
                   PARTITION BY {fields}
               ) AS duplicate_copy
        FROM raw_{table}
    """)


def classify(db: DuckDBPyConnection, table: str) -> None:
    """One ordered CASE gives each source record at most one rejection."""
    first, *optional = DATE_FIELDS[table]
    required = ["patient_key", f"raw_{first}"]
    joins = ""
    extras = []
    checks = [("duplicate_copy", "EXACT_DUPLICATE")]
    if table == "patients":
        extras.append("countif(NOT duplicate_copy) OVER (PARTITION BY patient_key) AS variants")
        checks.append(("patient_key IS NOT NULL AND variants > 1", "CONFLICTING_PATIENT_ID"))
    else:
        required.append("clinical_code")
        joins = "LEFT JOIN normalized_patients p ON c.patient_key = p.id"
    if table == "medications":
        required.append("product")
    if table == "observations":
        required.append("nullif(result_text, '')")
    checks.append((" OR ".join(f"{x} IS NULL" for x in required), "MISSING_REQUIRED_FIELD"))
    if table != "patients":
        checks.append(("p.id IS NULL", "UNKNOWN_PATIENT"))
    for field in DATE_FIELDS[table]:
        extras.append(f"calendar_day(raw_{field}) AS day_{field}")
        checks.append((f"raw_{field} IS NOT NULL AND day_{field} IS NULL", "INVALID_DATE"))
    if optional:
        checks.append((f"day_{optional[0]} < day_{first}", "REVERSED_DATE_INTERVAL"))

    if table == "medications":
        joins += " LEFT JOIN ingredients i ON i.code = c.clinical_code"
        # Full product/ingredient match avoids substrings and combination products.
        extras.extend([
            r"""regexp_full_match(regexp_replace(lower(product), '\s+', ' ', 'g'),
                '([0-9]+ hr )?metformin( hydrochloride| hcl)?( [0-9]+(\.[0-9]+)? mg)?( (extended release|er|xr|oral|tablet|solution|\[glucophage\]))*'
                ) AS metformin_name""",
            """CASE WHEN clinical_code = '860975' AND NOT metformin_name THEN NULL
                    WHEN i.label IS NULL AND metformin_name THEN 'metformin'
                    ELSE i.label END AS generic_name""",
        ])
    if table == "observations":
        joins += " LEFT JOIN unit_rules u ON u.code = c.clinical_code"
        extras.extend([
            "try_cast(result_text AS DOUBLE) AS parsed_number",
            """u.label IS NOT NULL OR coalesce(kind IN ('numeric','number','quantity'), false)
                OR (kind IS NULL AND parsed_number IS NOT NULL) AS is_numeric""",
            """CASE
                WHEN clinical_code = '10834-0' AND unit = 'g/dL' THEN 'g/L'
                WHEN u.label = 'U/L' AND unit IN ('[iU]/L','IU/L') THEN 'U/L'
                WHEN u.label = '%' AND lower(unit) IN ('percent','pct') THEN '%'
                ELSE unit END AS canonical_unit""",
            """CASE WHEN clinical_code = '10834-0' AND unit = 'g/dL'
                THEN parsed_number * 10 ELSE parsed_number END AS magnitude""",
        ])
        checks.extend([
            ("is_numeric AND clean_field(result_text) IS NULL", "MISSING_REQUIRED_FIELD"),
            ("is_numeric AND NOT coalesce(isfinite(magnitude), false)", "INVALID_NUMERIC_VALUE"),
            ("is_numeric AND (u.label IS NULL OR canonical_unit IS DISTINCT FROM u.label)",
             "INCOMPATIBLE_UNIT"),
            ("NOT is_numeric AND unit IS NOT NULL AND unit NOT IN ('{nominal}', 'ratio')",
             "INCOMPATIBLE_UNIT"),
        ])
    reasons = " ".join(f"WHEN {condition} THEN '{reason}'" for condition, reason in checks)
    db.execute(f"""
        CREATE TEMP TABLE classified AS
        SELECT c.*, {", ".join(extras)}, CASE {reasons} END AS reason
        FROM candidate c {joins}
    """)
    db.execute("DROP TABLE candidate")


# Projection, followed by the predicate used to count transformed retained rows.
OUTPUTS = {
    "patients": (
        "patient_key AS id, day_birthdate AS birthdate, day_deathdate AS deathdate",
        "false",
    ),
    "conditions": (
        "patient_key AS patient, clinical_code AS code, day_start AS start, day_stop AS stop",
        "false",
    ),
    "medications": (
        """patient_key AS patient, clinical_code AS code, day_start AS start, day_stop AS stop,
           product AS description, generic_name, coalesce(generic_name = 'metformin', false)
           AS is_metformin""",
        "generic_name IS NOT NULL",
    ),
    "observations": (
        """patient_key AS patient, clinical_code AS code, day_date AS date,
           CASE WHEN is_numeric THEN 'numeric' ELSE 'text' END AS type,
           CASE WHEN is_numeric THEN magnitude END AS numeric_value,
           CASE WHEN NOT is_numeric THEN result_text END AS text_value,
           canonical_unit AS units""",
        "unit IS DISTINCT FROM canonical_unit OR unit_cleaned",
    ),
}


def normalize(db: DuckDBPyConnection) -> None:
    """Build the four temporary Phase 4 inputs and a reconciled run summary."""
    load_rules(db)
    db.execute("""
        CREATE TEMP TABLE normalization_stats (
            source_file VARCHAR PRIMARY KEY, staged_count BIGINT, retained_count BIGINT,
            rejected_count BIGINT, duplicate_count BIGINT, changed_count BIGINT,
            date_count BIGINT, mapped_count BIGINT, unmapped_count BIGINT,
            unit_change_count BIGINT, duration_seconds DOUBLE,
            CHECK (staged_count = retained_count + rejected_count)
        )
    """)
    for table, (projection, changed) in OUTPUTS.items():
        started = perf_counter()
        filename = f"{table}.csv"
        prepare_source(db, table)
        classify(db, table)
        db.execute("""
            INSERT INTO rejection_audit
            SELECT source_file, record_number, reason, explanation, 'normalization'
            FROM classified JOIN reasons USING (reason)
        """)
        db.execute(f"""
            CREATE TEMP TABLE normalized_{table} AS
            SELECT source_file, record_number, {projection}
            FROM classified WHERE reason IS NULL
        """)
        date_changes = " OR ".join(
            f"length(raw_{field}) > 10" for field in DATE_FIELDS[table]
        )
        mapped = changed if table == "medications" else "false"
        unmapped = "generic_name IS NULL" if table == "medications" else "false"
        units = changed if table == "observations" else "false"
        db.execute(f"""
            INSERT INTO normalization_stats
            WITH changes AS (
                SELECT count(*) FILTER ({date_changes} OR {changed}),
                       count(*) FILTER ({date_changes}), count(*) FILTER ({mapped}),
                       count(*) FILTER ({unmapped}), count(*) FILTER ({units})
                FROM classified WHERE reason IS NULL
            ), rejected AS (
                SELECT count(*) AS removals,
                       count(*) FILTER (reason_code = 'EXACT_DUPLICATE') AS duplicates
                FROM rejection_audit WHERE source_file = ? AND stage = 'normalization'
            )
            SELECT source_file, staged_count, (SELECT count(*) FROM normalized_{table}),
                   removals, duplicates, changes.*, ?
            FROM ingestion_stats CROSS JOIN rejected CROSS JOIN changes
            WHERE source_file = ?
        """, [filename, perf_counter() - started, filename])
        db.execute("DROP TABLE classified")

