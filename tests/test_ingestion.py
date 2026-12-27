"""Small, entirely synthetic inputs for the Phase 2 entry points."""

import sys
from pathlib import Path

import duckdb
import pytest

from medishield.__main__ import main
from medishield.config import PipelineConfig
from medishield.database import processing_database
from medishield.ingestion import IngestionError, ingest, stage_file, validate_headers


@pytest.fixture
def config(tmp_path: Path) -> PipelineConfig:
    directory = tmp_path / "input with spaces"
    directory.mkdir()
    files = {
        "patients.csv": "Id,BIRTHDATE,FIRST\nprivate-key,2000-01-01,private-name\n",
        "conditions.csv": "START,PATIENT,CODE\n2020-01-01,private-key,001\n",
        "medications.csv": (
            "START,PATIENT,CODE,DESCRIPTION\n"
            '2020-02-01,private-key,002,"example, tablet"\n'
        ),
        "observations.csv": (
            "PATIENT,DATE,CODE,VALUE,UNITS\nprivate-key,2020-03-01,003,7,%\n"
        ),
    }
    for name, data in files.items():
        (directory / name).write_text(data, encoding="utf-8")
    return PipelineConfig(directory, tmp_path / "reports" / "run.duckdb")


def test_success_and_persistent_tables(config: PipelineConfig) -> None:
    results = ingest(config)
    assert {row.source_file for row in results} == {
        "patients.csv", "conditions.csv", "medications.csv", "observations.csv"
    }
    for row in results:
        assert row.source_count == row.staged_count == 1
        assert row.rejected_count == 0
        assert row.duration_seconds >= 0
        assert row.status == "staged"
    with duckdb.connect(str(config.database), read_only=True) as db:
        assert db.execute("SHOW TABLES").fetchall() == [
            ("ingestion_stats",), ("rejection_audit",)
        ]
        assert db.execute("SELECT count(*) FROM rejection_audit").fetchone() == (0,)
    assert list(config.database.parent.iterdir()) == [config.database]


def test_missing_file(config: PipelineConfig) -> None:
    (config.input_dir / "medications.csv").unlink()
    with pytest.raises(IngestionError, match="medications.csv is missing"):
        ingest(config)
    assert not config.database.exists()


@pytest.mark.parametrize("header", ["ID", "ID,BIRTHDATE,id", "ID,BIRTHDATE,RECORD_NUMBER"])
def test_invalid_header(config: PipelineConfig, header: str) -> None:
    (config.input_dir / "patients.csv").write_text(header + "\n", encoding="utf-8")
    with pytest.raises(IngestionError, match="header"):
        ingest(config)
    assert not config.database.exists()


def test_audit_and_reconciliation(config: PipelineConfig) -> None:
    path = config.input_dir / "patients.csv"
    path.write_text(
        'Id,BIRTHDATE,FIRST\nprivate-key,2000-01-01,"first\nline"\n'
        "private-key,private-name\n"
        "private-key,2000-01-01,private-name,private-address,extra\n"
        "private-key,2000-01-01,private-name\n",
        encoding="utf-8",
    )
    result = ingest(config)[0]
    assert (result.source_count, result.staged_count, result.rejected_count) == (4, 2, 2)
    assert result.status == "staged_with_rejections"
    with duckdb.connect(str(config.database), read_only=True) as db:
        rows = db.execute("SELECT * FROM rejection_audit ORDER BY record_number").fetchall()
        assert rows == [
            ("patients.csv", number, "CSV_FIELD_COUNT",
             "Field count differs from the header.", "ingestion")
            for number in (2, 3)
        ]
        assert db.execute("""
            SELECT count(*) FROM ingestion_stats
            WHERE source_count = staged_count + rejected_count
        """).fetchone() == (4,)
    assert b"private-" not in config.database.read_bytes()


def test_staging_preserves_logical_positions_and_strings(config: PipelineConfig) -> None:
    path = config.input_dir / "conditions.csv"
    path.write_text(
        'START,PATIENT,CODE\n"first\nline",private-key,001\n'
        "too,few\n2020-01-02,private-key,003\n",
        encoding="utf-8",
    )
    headers = validate_headers(config.input_dir)
    with processing_database() as db:
        assert db.execute("SELECT current_setting('temp_directory')").fetchone() == ("",)
        stage_file(db, config.input_dir, "conditions", headers["conditions"])
        assert db.execute("""
            SELECT source_file, record_number, code FROM raw_conditions ORDER BY 2
        """).fetchall() == [("conditions.csv", 1, "001"), ("conditions.csv", 3, "003")]


def test_unclosed_quote_fails_privately(
    config: PipelineConfig, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = config.input_dir / "observations.csv"
    with path.open("a", encoding="utf-8") as stream:
        stream.write('private-key,"private-value\n')
    monkeypatch.setattr(sys, "argv", ["medishield", "--input-dir", str(config.input_dir),
                                     "--database", str(config.database)])
    assert main() == 1
    output = capsys.readouterr()
    assert not output.out
    assert "observations.csv" in output.err
    assert "private-" not in output.err
    assert str(config.input_dir) not in output.err
    assert not config.database.exists()


def test_repeat_replaces_and_failure_preserves_report(config: PipelineConfig) -> None:
    path = config.input_dir / "observations.csv"
    original = path.read_bytes()
    with path.open("a", encoding="utf-8") as stream:
        stream.write("too,few\n")
    ingest(config)
    ingest(config)
    with duckdb.connect(str(config.database), read_only=True) as db:
        assert db.execute("SELECT count(*) FROM ingestion_stats").fetchone() == (4,)
        assert db.execute("SELECT count(*) FROM rejection_audit").fetchone() == (1,)
    path.write_bytes(original + b'bad,"unclosed')
    with pytest.raises(IngestionError):
        ingest(config)
    with duckdb.connect(str(config.database), read_only=True) as db:
        assert db.execute("SELECT count(*) FROM rejection_audit").fetchone() == (1,)
    path.write_bytes(original)
    ingest(config)
    with duckdb.connect(str(config.database), read_only=True) as db:
        assert db.execute("SELECT count(*) FROM rejection_audit").fetchone() == (0,)


def test_skipped_blank_record_blocks_publication(config: PipelineConfig) -> None:
    with (config.input_dir / "patients.csv").open("a", encoding="utf-8") as stream:
        stream.write("\n")
    with pytest.raises(IngestionError, match="ambiguous CSV"):
        ingest(config)
    assert not config.database.exists()


def test_output_transaction_rolls_back(config: PipelineConfig) -> None:
    config.database.parent.mkdir()
    with duckdb.connect(str(config.database)) as db:
        db.execute("CREATE TABLE ingestion_stats AS SELECT 1 AS previous_snapshot")
        # A conflicting view prevents replacement of the second report table.
        db.execute("CREATE VIEW rejection_audit AS SELECT 1 AS existing_view")
    with pytest.raises(IngestionError, match="save the ingestion report"):
        ingest(config)
    with duckdb.connect(str(config.database), read_only=True) as db:
        assert db.execute("SELECT previous_snapshot FROM ingestion_stats").fetchall() == [(1,)]
