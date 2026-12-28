"""Exercise the restricted database and the public count policy separately."""

import hmac
import secrets
import sys
from pathlib import Path

import duckdb
import pytest

from medishield.__main__ import main
from medishield.config import PipelineConfig
from medishield.ingestion import IngestionError, ingest
from medishield.keys import KEY_FILE, KEY_VARIABLE, load_key
from medishield.privacy import FIELDS, release_patient_count


@pytest.fixture
def config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> PipelineConfig:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv(KEY_VARIABLE, raising=False)
    files = {
        "patients": "Id,BIRTHDATE,FIRST\nprivate-person,1980-02-29,private-name\n",
        "conditions": "PATIENT,START,CODE,ENCOUNTER\nprivate-person,2020-01-01,001,private-visit\n",
        "medications": "PATIENT,START,CODE,DESCRIPTION\nprivate-person,2021-01-01,002,private-product\n",
        "observations": (
            "PATIENT,DATE,CODE,VALUE,UNITS,TYPE\n"
            "private-person,2022-01-01,4548-4,6.2,%,numeric\n"
            "private-person,2022-01-02,003,private-text,,text\n"
        ),
    }
    for name, data in files.items():
        (tmp_path / f"{name}.csv").write_text(data, encoding="utf8")
    return PipelineConfig(tmp_path, tmp_path / "clinical.duckdb")


@pytest.mark.parametrize("duplicate", [False, True])
def test_cli_keeps_counts_restricted(config, monkeypatch, capsys, duplicate: bool) -> None:
    if duplicate:
        with (config.input_dir / "patients.csv").open("a", encoding="utf8") as stream:
            stream.write("private-person,1980-02-29,private-name\n")
    monkeypatch.setattr(sys, "argv", ["medishield", "--input-dir", str(config.input_dir),
                                     "--database", str(config.database), "--init-key"])
    assert main() == 0
    output = capsys.readouterr()
    assert not output.err
    assert output.out.split(" in ")[0] == "Pipeline complete"
    assert "=" not in output.out
    with duckdb.connect(str(config.database), read_only=True) as db:
        assert db.execute("""
            SELECT source_count, retained_count, n.rejected_count
            FROM ingestion_stats JOIN normalization_stats n USING (source_file)
            WHERE source_file='patients.csv'
        """).fetchone() == (1 + duplicate, 1, int(duplicate))
        assert db.execute("""
            SELECT count(*) FROM rejection_audit WHERE reason_code='EXACT_DUPLICATE'
        """).fetchone()[0] == int(duplicate)


@pytest.mark.parametrize("statement", [
    "UPDATE normalized_medications SET code='314076', generic_name='metformin'",
    "UPDATE normalized_medications SET generic_name='123456789'",
    "UPDATE normalized_observations SET units='g/L' WHERE code='4548-4'",
    "UPDATE normalized_observations SET code='123456789' WHERE numeric_value IS NOT NULL",
])
def test_publication_checks_reviewed_fields(config, monkeypatch, statement: str) -> None:
    from medishield import ingestion

    normalize = ingestion.normalize

    def corrupt(db: duckdb.DuckDBPyConnection) -> None:
        normalize(db)
        db.execute(statement)

    monkeypatch.setattr(ingestion, "normalize", corrupt)
    with pytest.raises(IngestionError, match="Clinical privacy validation failed"):
        ingest(config, protect_clinical=True, initialize_key=True)
    assert not config.database.exists()


@pytest.mark.parametrize("count", [0, 1, 9, 10, 11])
def test_release(count: int) -> None:
    response = release_patient_count(count)
    assert response == {"suppressed": count < 10, "count": None if count < 10 else count}


@pytest.mark.parametrize("count", [True, -1, 1.2, "9"])
def test_invalid_release(count: object) -> None:
    with pytest.raises(ValueError, match="^Invalid aggregate"):
        release_patient_count(count)


def test_local_reuse_rotation_and_minimization(
    config: PipelineConfig, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    tokens = []
    for run in range(3):
        if run == 2:
            monkeypatch.setenv(KEY_VARIABLE, secrets.token_hex(32))
        ingest(config, protect_clinical=True, initialize_key=run == 0)
        expected = hmac.digest(load_key(), b"medishield:v1:patient\x00private-person", "sha256").hex()
        with duckdb.connect(str(config.database), read_only=True) as db:
            assert {t for t, in db.execute("SHOW TABLES").fetchall()} == {
                *FIELDS, "rejection_audit", "ingestion_stats", "normalization_stats"
            }
            for table, fields in FIELDS.items():
                assert [x[0] for x in db.execute(f"FROM {table} LIMIT 0").description] == [
                    "patient_token", *fields
                ]
                matches, total = db.execute(
                    f"SELECT count(*) FILTER (patient_token=?), count(*) FROM {table}",
                    [expected],
                ).fetchone()
                assert matches == total == (2 if table == "observations" else 1)
            assert db.execute("""
                SELECT count(*) FROM observations WHERE numeric_value=6.2
                AND date=DATE '2022-01-01' AND units='%'
            """).fetchone() == (1,)
        tokens.append(expected)
    assert tokens[0] == tokens[1]
    assert tokens[1] != tokens[2]
    assert b"private-" not in config.database.read_bytes()
    assert capsys.readouterr() == ("", "")


def test_bad_configuration_fails_closed(config: PipelineConfig, monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(IngestionError, match="Key unavailable"):
        ingest(config, protect_clinical=True)
    assert not config.database.exists()
    ingest(config, protect_clinical=True, initialize_key=True)
    monkeypatch.setenv(KEY_VARIABLE, "private-invalid-secret")
    with pytest.raises(IngestionError) as failure:
        ingest(config, protect_clinical=True)
    assert "private" not in str(failure.value)
    monkeypatch.delenv(KEY_VARIABLE)
    KEY_FILE.write_text("broken", encoding="ascii")
    with pytest.raises(IngestionError, match="Key unavailable"):
        ingest(config, protect_clinical=True, initialize_key=True)
    KEY_FILE.unlink()
    with pytest.raises(IngestionError, match="Key unavailable"):
        ingest(config, protect_clinical=True, initialize_key=True)
    assert not KEY_FILE.exists()


def test_failed_validation_preserves_snapshot(config: PipelineConfig) -> None:
    ingest(config, protect_clinical=True, initialize_key=True)
    with duckdb.connect(str(config.database)) as db:
        db.execute("CREATE TABLE unexpected (x INT)")
    with (config.input_dir / "conditions.csv").open("a", encoding="utf8") as stream:
        stream.write("private-person,2020-01-02,004,private-visit\n")
    with pytest.raises(IngestionError):
        ingest(config, protect_clinical=True)
    with duckdb.connect(str(config.database), read_only=True) as db:
        assert db.execute("SELECT count(*) FROM conditions").fetchone() == (1,)


def test_source_identifier_overlap_blocks_publication(config: PipelineConfig) -> None:
    key = load_key(initialize=True)
    overlap = hmac.digest(key, b"medishield:v1:patient\x00private-person", "sha256").hex()
    with (config.input_dir / "patients.csv").open("a", encoding="utf8") as stream:
        stream.write(f"{overlap},invalid,private-name\n")
    with pytest.raises(IngestionError, match="Clinical privacy validation failed"):
        ingest(config, protect_clinical=True)
    assert not config.database.exists()


def test_code_field_cannot_publish_free_text(config: PipelineConfig) -> None:
    with (config.input_dir / "conditions.csv").open("a", encoding="utf8") as stream:
        stream.write("private-person,2020-01-02,private-name,private-visit\n")
    with pytest.raises(IngestionError, match="Clinical privacy validation failed"):
        ingest(config, protect_clinical=True, initialize_key=True)
    assert not config.database.exists()

