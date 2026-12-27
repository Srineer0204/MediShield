"""Synthetic examples only. Inspect clinical fields inside the temporary session."""

from datetime import date
from pathlib import Path

import duckdb
import pytest

from medishield.config import PipelineConfig
from medishield.database import processing_database
from medishield.ingestion import ingest, stage_file, validate_headers
from medishield.normalization import normalize


@pytest.fixture
def inputs(tmp_path: Path) -> PipelineConfig:
    files = {
        "patients": (
            "Id,BIRTHDATE,DEATHDATE,FIRST\n"
            "secret-a,2000-02-29,,secret-name\n"
            "secret-a,2000-02-29,,secret-name\n"
            "secret-b,2001-01-01,,another\n"
            "secret-b,2002-01-01,,another\n"
            "secret-c,2003-02-29,,missing\n"
            "secret-d,2000-01-01,1999-12-31,other\n"
            ",2000-01-01,,other\n"
        ),
        "conditions": (
            "PATIENT,START,STOP,CODE,ENCOUNTER\n"
            "secret-a,2020-01-01,,001,one\n"
            "secret-a,2020-01-01,,001,one\n"
            "secret-a,2020-01-01,,001,two\n"
            "secret-a,2020-01-01,broken,001,three\n"
            "secret-b,2020-01-01,,001,one\n"
            "secret-z,2020-01-01,,001,one\n"
            "secret-a,2020-01-01,, ,one\n"
        ),
        "medications": (
            "PATIENT,START,STOP,CODE,DESCRIPTION\n"
            "secret-a,2021-01-01T00:05:00+14:00,null,860975,"
            "24 HR Metformin hydrochloride 500 MG Extended Release Oral Tablet\n"
            "secret-a,2021-01-02,2021-01-01,860975,metformin\n"
            "secret-a,2021-01-03,,new,METFORMIN HCl 850 mg oral tablet\n"
            "secret-a,2021-01-04,,new,nonmetformin\n"
            "secret-a,2021-01-05,,new,metformin / another drug\n"
            "secret-a,2021-01-06,,314076,Lisinopril 10 MG Oral Tablet\n"
            "secret-a,2021-01-07,,860975,unrelated\n"
            "secret-a,2021-01-08,,new,\n"
            "secret-a,2021-01-09T24:01:00Z,,new,example\n"
        ),
        "observations": (
            "PATIENT,DATE,CODE,VALUE,UNITS,TYPE\n"
            "secret-a,2022-01-01T23:59:00-10:00,4548-4,6.1,percent,numeric\n"
            "secret-a,2022-01-01,4548-4,NaN,%,numeric\n"
            "secret-a,2022-01-01,4548-4,infinity,%,numeric\n"
            "secret-a,2022-01-01,4548-4,negative,%,text\n"
            "secret-a,2022-01-01,4548-4,6.0,mmol/mol,numeric\n"
            "secret-a,2022-01-01,4548-4,6.0,,numeric\n"
            "secret-a,2022-01-01,10834-0,3.1,g/dL,numeric\n"
            "secret-a,2022-01-01,1920-8,18,[iU]/L,numeric\n"
            "secret-a,2022-01-01,33914-3,70,mL/min,numeric\n"
            "secret-a,2022-01-01,survey,NA,null,text\n"
            "secret-a,2022-01-01,survey,negative,,text\n"
            "secret-a,2022-01-01,survey,negative,,text\n"
            "secret-a,2022-01-01,4548-4,6.2,%,numeric\n"
            "secret-a,2022-01-01,4548-4,,%,numeric\n"
        ),
    }
    for table, data in files.items():
        (tmp_path / f"{table}.csv").write_text(data, encoding="utf-8")
    return PipelineConfig(tmp_path, tmp_path / "results.duckdb")


@pytest.fixture
def session(inputs: PipelineConfig):
    with processing_database() as db:
        for table, columns in validate_headers(inputs.input_dir).items():
            stage_file(db, inputs.input_dir, table, columns)
        normalize(db)
        yield db


def test_keys_and_duplicates(session: duckdb.DuckDBPyConnection) -> None:
    assert session.execute("""
        SELECT record_number, deathdate FROM normalized_patients
    """).fetchall() == [(1, None)]
    assert session.execute("""
        SELECT record_number, code, stop FROM normalized_conditions ORDER BY 1
    """).fetchall() == [(1, "001", None), (3, "001", None)]
    assert session.execute("""
        SELECT record_number, reason_code FROM rejection_audit
        WHERE source_file='patients.csv' ORDER BY 1
    """).fetchall() == [
        (2, "EXACT_DUPLICATE"), (3, "CONFLICTING_PATIENT_ID"),
        (4, "CONFLICTING_PATIENT_ID"), (5, "INVALID_DATE"),
        (6, "REVERSED_DATE_INTERVAL"), (7, "MISSING_REQUIRED_FIELD"),
    ]
    assert session.execute("""
        SELECT record_number, reason_code FROM rejection_audit
        WHERE source_file='conditions.csv' ORDER BY 1
    """).fetchall() == [
        (2, "EXACT_DUPLICATE"), (4, "INVALID_DATE"), (5, "UNKNOWN_PATIENT"),
        (6, "UNKNOWN_PATIENT"), (7, "MISSING_REQUIRED_FIELD"),
    ]


def test_drugs_and_calendar(session: duckdb.DuckDBPyConnection) -> None:
    assert session.execute("""
        SELECT code, start, stop FROM normalized_medications WHERE record_number=1
    """).fetchall() == [("860975", date(2021, 1, 1), None)]
    assert session.execute("""
        SELECT record_number, generic_name, is_metformin
        FROM normalized_medications ORDER BY 1
    """).fetchall() == [
        (1, "metformin", True), (3, "metformin", True), (4, None, False),
        (5, None, False), (6, "lisinopril", False), (7, None, False),
    ]
    assert session.execute("""
        SELECT record_number, reason_code FROM rejection_audit
        WHERE source_file='medications.csv' ORDER BY 1
    """).fetchall() == [
        (2, "REVERSED_DATE_INTERVAL"), (8, "MISSING_REQUIRED_FIELD"), (9, "INVALID_DATE")
    ]


def test_observation_types_and_units(session: duckdb.DuckDBPyConnection) -> None:
    assert session.execute("""
        SELECT record_number, numeric_value, units, text_value
        FROM normalized_observations ORDER BY 1
    """).fetchall() == [
        (1, 6.1, "%", None), (7, 31.0, "g/L", None), (8, 18.0, "U/L", None),
        (10, None, None, "NA"), (11, None, None, "negative"), (13, 6.2, "%", None),
    ]
    assert session.execute("""
        SELECT DISTINCT date FROM normalized_observations
    """).fetchall() == [(date(2022, 1, 1),)]
    assert session.execute("""
        SELECT record_number, reason_code FROM rejection_audit
        WHERE source_file='observations.csv' ORDER BY 1
    """).fetchall() == [
        (2, "INVALID_NUMERIC_VALUE"), (3, "INVALID_NUMERIC_VALUE"),
        (4, "INVALID_NUMERIC_VALUE"), (5, "INCOMPATIBLE_UNIT"),
        (6, "INCOMPATIBLE_UNIT"), (9, "INCOMPATIBLE_UNIT"),
        (12, "EXACT_DUPLICATE"), (14, "MISSING_REQUIRED_FIELD"),
    ]


def test_reports_are_private_and_repeatable(inputs: PipelineConfig) -> None:
    snapshots = []
    for _ in range(2):
        ingest(inputs, normalize_clinical=True)
        with duckdb.connect(str(inputs.database), read_only=True) as db:
            assert db.execute("SHOW TABLES").fetchall() == [
                ("ingestion_stats",), ("normalization_stats",), ("rejection_audit",)
            ]
            stats = db.execute("""
                SELECT * EXCLUDE(duration_seconds) FROM normalization_stats ORDER BY 1
            """).fetchall()
            audit = db.execute("SELECT * FROM rejection_audit ORDER BY 1, 2").fetchall()
            assert len(stats) == 4
            assert all(row[1] == row[2] + row[3] for row in stats)
            assert len(audit) == sum(row[3] for row in stats)
            assert sum(row[4] for row in stats) == 3
            assert "secret-" not in str(audit)
            snapshots.append((stats, audit))
    assert snapshots[0] == snapshots[1]
    assert b"secret-" not in inputs.database.read_bytes()


def test_header_only_and_missing_optional_columns(inputs: PipelineConfig) -> None:
    (inputs.input_dir / "patients.csv").write_text(
        "Id,BIRTHDATE\nsecret-a,2000-02-29\n", encoding="utf-8"
    )
    (inputs.input_dir / "observations.csv").write_text(
        "PATIENT,DATE,CODE,VALUE,UNITS\n", encoding="utf-8"
    )
    ingest(inputs, normalize_clinical=True)
    with duckdb.connect(str(inputs.database), read_only=True) as db:
        assert db.execute("""
            SELECT * EXCLUDE(source_file, duration_seconds) FROM normalization_stats
            WHERE source_file = 'observations.csv'
        """).fetchone() == (0,) * 9
        assert db.execute("""
            SELECT retained_count, duplicate_count FROM normalization_stats
            WHERE source_file = 'patients.csv'
        """).fetchone() == (1, 0)

