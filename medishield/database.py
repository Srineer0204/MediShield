"""Keep raw data in memory and publish only the completed audit snapshot."""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import duckdb


@contextmanager
def processing_database() -> Iterator[duckdb.DuckDBPyConnection]:
    # An in-memory database can still spill to disk unless spilling is disabled.
    with duckdb.connect(":memory:", config={"temp_directory": ""}) as connection:
        connection.execute("SET enable_progress_bar = false")
        connection.execute("""
            CREATE TEMP TABLE ingestion_stats (
                source_file VARCHAR PRIMARY KEY,
                source_count BIGINT NOT NULL,
                staged_count BIGINT NOT NULL,
                rejected_count BIGINT NOT NULL,
                duration_seconds DOUBLE NOT NULL,
                status VARCHAR NOT NULL,
                CHECK (source_count = staged_count + rejected_count)
            )
        """)
        connection.execute("""
            CREATE TEMP TABLE rejection_audit (
                source_file VARCHAR,
                record_number BIGINT,
                reason_code VARCHAR NOT NULL,
                reason_description VARCHAR NOT NULL,
                stage VARCHAR NOT NULL,
                PRIMARY KEY (source_file, record_number, stage)
            )
        """)
        yield connection


def publish(
    connection: duckdb.DuckDBPyConnection, path: Path, *, normalized: bool = False
) -> None:
    """Atomically replace the completed run's operational tables."""
    path.parent.mkdir(parents=True, exist_ok=True)
    connection.execute("ATTACH ? AS report", [str(path.resolve())])
    connection.execute("BEGIN TRANSACTION")
    try:
        tables = ["ingestion_stats", "rejection_audit"]
        if normalized:
            tables.append("normalization_stats")
        else:
            connection.execute("DROP TABLE IF EXISTS report.main.normalization_stats")
        for table in tables:
            connection.execute(
                f"CREATE OR REPLACE TABLE report.main.{table} AS "
                f"SELECT * FROM temp.main.{table}"
            )
        connection.execute("COMMIT")
    except Exception:
        connection.execute("ROLLBACK")
        raise
