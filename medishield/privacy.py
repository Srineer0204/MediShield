"""Build restricted clinical projections and validate the publication transaction."""

import hmac

from duckdb import DuckDBPyConnection

from .date_shift import prepare_shifts
from .normalization import DATE_FIELDS

FIELDS = {
    "patients": ("birthdate",),
    "conditions": ("code", "start"),
    "medications": ("code", "generic_name", "start"),
    "observations": ("code", "date", "numeric_value", "units"),
}


def check_destination(db: DuckDBPyConnection, metadata: list[str]) -> None:
    """Accept a dedicated empty database or a recognized MediShield schema."""
    objects = db.execute("""
        SELECT table_schema, table_name, table_type FROM information_schema.tables
        WHERE table_catalog='report'
    """).fetchall()
    for schema, table, kind in objects:
        if schema != "main" or kind != "BASE TABLE":
            raise ValueError("Unexpected destination object.")
        if table in FIELDS:
            source = f"approved_{table}"
        elif table in metadata:
            source = f"temp.main.{table}"
        else:
            raise ValueError("Unexpected destination table.")
        expected = db.execute(f"DESCRIBE SELECT * FROM {source}").fetchall()
        actual = db.execute(f"DESCRIBE SELECT * FROM report.main.{table}").fetchall()
        if [row[:2] for row in expected] != [row[:2] for row in actual]:
            raise ValueError("Unexpected destination columns.")
    if db.execute("""
        SELECT EXISTS (FROM duckdb_functions() WHERE database_name='report')
            OR EXISTS (FROM duckdb_sequences() WHERE database_name='report')
    """).fetchone()[0]:
        raise ValueError("Unexpected destination object.")


def release_patient_count(count: int) -> dict[str, int | bool | None]:
    if type(count) is not int or count < 0:
        raise ValueError("Invalid aggregate.")
    return {"suppressed": count < 10, "count": count if count >= 10 else None}


def protect(db: DuckDBPyConnection, key: bytes, *, shift_dates: bool = False) -> None:
    if len(key) != 32:
        raise ValueError("Invalid key configuration.")

    def token(identifier: str) -> str:
        message = b"medishield:v1:patient\x00" + identifier.encode("utf-8")
        return hmac.digest(key, message, "sha256").hex()

    db.create_function("patient_token", token)
    db.execute("""
        CREATE TEMP TABLE linkage AS
        SELECT id, patient_token(id) AS patient_token FROM normalized_patients
    """)
    if db.execute("""
        SELECT count(*) <> count(DISTINCT patient_token)
            OR EXISTS (SELECT 1 FROM linkage JOIN raw_patients ON patient_token = trim(raw_patients.id))
        FROM linkage
    """).fetchone()[0]:
        raise ValueError("Invalid patient linkage.")
    if shift_dates:
        prepare_shifts(db, key)
    shift_join = "JOIN shifts s ON s.id = l.id" if shift_dates else ""
    for table, fields in FIELDS.items():
        identifier = "id" if table == "patients" else "patient"
        projection = ", ".join(
            f'n."{field}" + s.days AS "{field}"'
            if shift_dates and field in DATE_FIELDS[table] else f'n."{field}"'
            for field in fields
        )
        db.execute(f"""
            CREATE TEMP VIEW approved_{table} AS
            SELECT l.patient_token, {projection}
            FROM normalized_{table} n JOIN linkage l ON n.{identifier} = l.id
            {shift_join}
        """)
        if table != "patients":
            pattern = "[0-9]{1,18}"
            if table == "observations":
                pattern += "(-[0-9])?|DALY|QALY|QOLS"
            if db.execute(f"""
                SELECT EXISTS (SELECT 1 FROM approved_{table}
                    WHERE NOT regexp_full_match(code, ?))
            """, [pattern]).fetchone()[0]:
                raise ValueError("Unsupported clinical code format.")

    # Reuse the reviewed rules loaded during normalization. Unknown product
    # codes may still have a name derived from a verified metformin description.
    if db.execute("""
        SELECT EXISTS (
            FROM approved_medications m LEFT JOIN ingredients i USING (code)
            WHERE (i.label IS NOT NULL AND m.generic_name IS NOT NULL
                   AND m.generic_name <> i.label)
               OR (i.label IS NULL AND m.generic_name IS NOT NULL
                   AND m.generic_name <> 'metformin')
        ) OR EXISTS (
            FROM approved_observations o LEFT JOIN unit_rules u USING (code)
            WHERE (o.numeric_value IS NOT NULL OR u.label IS NOT NULL)
              AND (u.label IS NULL OR o.units IS DISTINCT FROM u.label)
        )
    """).fetchone()[0]:
        raise ValueError("Clinical vocabulary mismatch.")


def validate_snapshot(db: DuckDBPyConnection, tables: list[str]) -> None:
    actual = db.execute("""
        SELECT table_schema, table_name, table_type FROM information_schema.tables
        WHERE table_catalog='report'
    """).fetchall()
    if set(actual) != {("main", t, "BASE TABLE") for t in tables}:
        raise ValueError("Unexpected database schema.")
    for table, fields in FIELDS.items():
        columns = [col[0] for col in db.execute(
            f"SELECT * FROM report.main.{table} LIMIT 0"
        ).description]
        if columns != ["patient_token", *fields]:
            raise ValueError("Unexpected clinical columns.")
        # Count plus multiset subtraction checks duplicates, linkage and every value.
        if db.execute(f"""
            SELECT (SELECT count(*) FROM report.main.{table}) <>
                   (SELECT count(*) FROM normalized_{table})
                OR EXISTS (FROM (SELECT * FROM approved_{table} EXCEPT ALL
                                 SELECT * FROM report.main.{table}))
        """).fetchone()[0]:
            raise ValueError("Clinical snapshot validation failed.")

