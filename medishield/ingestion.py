"""Validate CSV structure, stage strings in memory and reconcile source records."""

import csv
import re
from dataclasses import dataclass, replace
from pathlib import Path
from time import perf_counter

import duckdb

from .config import PipelineConfig
from .database import processing_database, publish, publish_shifted
from .normalization import normalize
from .keys import load_key
from .privacy import protect


# Minimum clinical columns. Other columns remain available for exact comparison.
REQUIRED_COLUMNS = {
    "patients": {"ID", "BIRTHDATE"},
    "conditions": {"PATIENT", "START", "CODE"},
    "medications": {"PATIENT", "START", "CODE", "DESCRIPTION"},
    "observations": {"PATIENT", "DATE", "CODE", "VALUE", "UNITS"},
}


class IngestionError(Exception):
    """An error safe to report to the operator."""


@dataclass(frozen=True)
class FileStats:
    source_file: str
    source_count: int
    staged_count: int
    rejected_count: int
    duration_seconds: float
    status: str
    retained_count: int | None = None
    normalization_rejections: int | None = None


def validate_headers(directory: Path) -> dict[str, list[str]]:
    headers = {}
    for table, required in REQUIRED_COLUMNS.items():
        path = directory / f"{table}.csv"
        if not path.is_file():
            raise IngestionError(f"{table}.csv is missing.")
        with path.open(encoding="utf-8-sig", newline="") as stream:
            header = next(csv.reader(stream, strict=True), [])
        columns = [name.upper() for name in header]
        if (
            not required.issubset(columns)
            or len(set(columns)) != len(columns)
            or any(not re.fullmatch(r"[A-Z_][A-Z_0-9]*", c) for c in columns)
            or {"SOURCE_FILE", "RECORD_NUMBER", "ORDINALITY"} & set(columns)
        ):
            raise IngestionError(f"{table}.csv has an invalid or incomplete header.")
        headers[table] = columns
    return headers


def check_structure(path: Path, columns: list[str]) -> tuple[int, list[int]]:
    """Independently check logical boundaries, including quoted newlines."""
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        if [name.upper() for name in next(reader, [])] != columns:
            raise IngestionError(f"{path.name} header changed during ingestion.")
        count = 0
        wrong_width = []
        for count, width in enumerate(map(len, reader), start=1):
            if width != len(columns):
                wrong_width.append(count)
        return count, wrong_width


def parse_csv(
    connection: duckdb.DuckDBPyConnection, path: Path, columns: list[str]
) -> tuple[int, int]:
    """Bulk parse as strings and audit only independently located width errors."""
    source_count, wrong_width = check_structure(path, columns)
    # DuckDB's reject tables contain raw text. Keep them in this memory-only DB.
    connection.execute(
        """
        CREATE TEMP TABLE parsed AS
        SELECT * FROM read_csv(
            ?, header=true, auto_detect=false, columns=?, parallel=false,
            strict_mode=true, store_rejects=true, rejects_limit=0
        ) WITH ORDINALITY
        """,
        [str(path.resolve()), dict.fromkeys(columns, "VARCHAR")],
    )
    # One malformed record may produce multiple errors for surplus fields.
    parser_errors = connection.execute("""
        SELECT DISTINCT line - 1 AS record_number, error_type
        FROM reject_errors ORDER BY record_number
    """).fetchall()
    rejected_positions = [number for number, _ in parser_errors]
    width_errors = {"MISSING COLUMNS", "TOO MANY COLUMNS"}
    if rejected_positions != wrong_width or any(
        reason not in width_errors for _, reason in parser_errors
    ):
        raise IngestionError(f"{path.name} has ambiguous CSV record boundaries.")

    connection.execute(
        """
        INSERT INTO rejection_audit
        SELECT DISTINCT ?, line - 1, 'CSV_FIELD_COUNT',
               'Field count differs from the header.', 'ingestion'
        FROM reject_errors
        """,
        [path.name],
    )
    connection.execute("DROP TABLE reject_errors")
    connection.execute("DROP TABLE reject_scans")
    return source_count, len(wrong_width)


def stage_file(
    connection: duckdb.DuckDBPyConnection, directory: Path, table: str, columns: list[str]
) -> FileStats:
    """Load one validated file. Only fixed schema keys are SQL table names."""
    if table not in REQUIRED_COLUMNS:
        raise IngestionError("Unknown source table.")
    started = perf_counter()
    path = directory / f"{table}.csv"
    source_count, expected_rejections = parse_csv(connection, path, columns)
    # Ordinality covers accepted rows only. Restore gaps at rejected positions.
    if expected_rejections:
        connection.execute(
            f"""
            CREATE TEMP TABLE raw_{table} AS
            WITH positions AS (
                SELECT records.record_number,
                       row_number() OVER (ORDER BY records.record_number) AS ordinality
                FROM range(1, ? + 1) AS records(record_number)
                ANTI JOIN rejection_audit AS audit
                  ON audit.source_file = ? AND audit.record_number = records.record_number
            )
            SELECT ? AS source_file, positions.record_number, parsed.* EXCLUDE (ordinality)
            FROM parsed JOIN positions USING (ordinality)
            """,
            [source_count, path.name, path.name],
        )
    else:
        connection.execute(
            f"""
            CREATE TEMP TABLE raw_{table} AS
            SELECT ? AS source_file, ordinality AS record_number, * EXCLUDE (ordinality)
            FROM parsed
            """,
            [path.name],
        )
    connection.execute("DROP TABLE parsed")
    staged = connection.execute(f"SELECT count(*) FROM raw_{table}").fetchone()[0]
    rejected = connection.execute(
        "SELECT count(*) FROM rejection_audit WHERE source_file = ?", [path.name]
    ).fetchone()[0]
    if rejected != expected_rejections or staged + rejected != source_count:
        raise IngestionError(f"{path.name} failed record reconciliation.")
    status = "staged_with_rejections" if rejected else "staged"
    duration = perf_counter() - started
    connection.execute(
        "INSERT INTO ingestion_stats VALUES (?, ?, ?, ?, ?, ?)",
        [path.name, source_count, staged, rejected, duration, status],
    )
    return FileStats(path.name, source_count, staged, rejected, duration, status)


def ingest(
    config: PipelineConfig, *, normalize_clinical: bool = False,
    protect_clinical: bool = False, initialize_key: bool = False,
    shift_dates: bool = False,
) -> list[FileStats]:
    """Publish a complete ingestion report or leave the previous report intact."""
    if shift_dates and (not protect_clinical or config.database.exists()):
        raise IngestionError("Date shifting requires a new protected database path.")
    if config.database.suffix.lower() not in {".duckdb", ".db"}:
        raise IngestionError("Choose a .duckdb or .db output file.")
    message = "Unable to validate input files."
    try:
        headers = validate_headers(config.input_dir)
        message = "Unable to initialize the processing database."
        with processing_database() as connection:
            results = []
            for table, columns in headers.items():
                message = f"{table}.csv could not be staged safely."
                results.append(stage_file(connection, config.input_dir, table, columns))
            if normalize_clinical or protect_clinical:
                message = "Clinical normalization or reconciliation failed."
                normalize(connection)
                counts = {
                    name: (retained, rejected)
                    for name, retained, rejected in connection.execute("""
                        SELECT source_file, retained_count, rejected_count
                        FROM normalization_stats
                    """).fetchall()
                }
                results = [
                    replace(
                        row,
                        retained_count=counts[row.source_file][0],
                        normalization_rejections=counts[row.source_file][1],
                    )
                    for row in results
                ]
            if protect_clinical:
                message = "Key unavailable or invalid. Configure the key before publication."
                key = load_key(initialize=initialize_key and not config.database.exists())
                message = "Clinical privacy validation failed."
                protect(connection, key, shift_dates=shift_dates)
            message = "Unable to save the ingestion report."
            if shift_dates:
                publish_shifted(connection, config.database)
            else:
                publish(connection, config.database, normalized=normalize_clinical or protect_clinical,
                        protected=protect_clinical)
            return results
    except IngestionError:
        raise
    except (OSError, csv.Error, duckdb.Error, ValueError, MemoryError):
        # Parser and database exceptions can include paths or complete records.
        raise IngestionError(message) from None
