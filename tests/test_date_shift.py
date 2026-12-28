"""Synthetic date-shift boundaries and publication checks."""

import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

from medishield.__main__ import main
from medishield.config import PipelineConfig
from medishield.date_shift import LIMIT, choose_days, completed_years
from medishield.ingestion import IngestionError, ingest
from medishield.keys import KEY_VARIABLE
from medishield.privacy import FIELDS
from medishield.research import protected_connection, run_query


def test_keyed_selection() -> None:
    def sample(key: bytes) -> list[int]:
        birth = date(1980, 1, 1)
        return [choose_days(key, str(i), birth, [], birth, birth) for i in range(12)]

    values = sample(bytes(32))
    assert values == sample(bytes(32))
    assert len(set(values)) > 1
    assert values != sample(bytes(range(32)))
    assert all(0 < abs(value) <= LIMIT for value in values)


@pytest.mark.parametrize("birth", [date(2000, 2, 29), date(2001, 3, 1), date(2002, 2, 28)])
def test_calendar_boundaries(birth: date) -> None:
    birthday = date(birth.year + 18, 3, 1) if birth.day == 29 else birth.replace(year=birth.year + 18)
    starts = [birthday - timedelta(days=1), birthday, birthday + timedelta(days=1)]
    for i in range(12):
        days = choose_days(bytes(32), str(i), birth, starts, birth, starts[-1])
        delta = timedelta(days=days)
        assert [completed_years(birth + delta, day + delta) for day in starts] == [17, 18, 18]


def test_calendar_limits_and_identity_fallback() -> None:
    birth = date(1980, 1, 1)
    assert choose_days(bytes(32), "fixture", birth, [], date.min, birth) > 0
    assert choose_days(bytes(32), "fixture", birth, [], birth, date.max) < 0
    assert choose_days(bytes(32), "fixture", birth, [], date.min, date.max) == 0


def test_shifted_snapshot(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv(KEY_VARIABLE, bytes(range(32)).hex())
    patients = ["Id,BIRTHDATE"]
    conditions = ["PATIENT,START,CODE"]
    medications = ["PATIENT,START,CODE,DESCRIPTION"]
    observations = ["PATIENT,DATE,CODE,VALUE,UNITS,TYPE"]
    for i in range(13):
        person = f"synthetic-only-{i}"
        patients.append(f"{person},2000-02-29")
        conditions.append(f"{person},2017-01-01,44054006")
        medications.append(f"{person},2018-03-01,860975,Metformin")
        if i == 10:
            medications.append(f"{person},2018-02-28,860975,Metformin")
        observations.append(f"{person},2018-03-01,4548-4,6.2,%,numeric")
        if i != 11:
            value = 5.7 if i == 12 else 6.2
            observations.append(f"{person},2018-03-02,4548-4,{value},%,numeric")
    observations.append("synthetic-only-0,,4548-4,6.2,%,numeric")
    for name, rows in zip(FIELDS, [patients, conditions, medications, observations]):
        (tmp_path / f"{name}.csv").write_text("\n".join(rows) + "\n", encoding="utf8")

    original = tmp_path / "original.duckdb"
    ingest(PipelineConfig(tmp_path, original), protect_clinical=True)
    shifted = tmp_path / "outputs" / "shifted.duckdb"
    monkeypatch.setattr(sys, "argv", ["medishield", "--input-dir", ".", "--shift-dates"])
    assert main() == 0
    for path in (original, shifted):
        assert run_query(path) == {"suppressed": False, "count": 10}
        with pytest.raises(IngestionError, match="new protected"):
            ingest(PipelineConfig(tmp_path, path), protect_clinical=True, shift_dates=True)
    assert b"synthetic-only-" not in shifted.read_bytes()
    with protected_connection(original) as before, protected_connection(shifted) as after:
        def births(db):
            return dict(db.execute("SELECT patient_token, birthdate FROM patients").fetchall())

        raw, moved = births(before), births(after)
        assert raw.keys() == moved.keys()
        assert all(raw[k] != moved[k] for k in raw)
        for table, field in (("conditions", "start"), ("medications", "start"),
                             ("observations", "date")):
            sql = f"SELECT patient_token, {field} FROM {table} ORDER BY 1, 2"
            expected = [(k, day + (moved[k] - raw[k])) for k, day in before.execute(sql).fetchall()]
            assert expected == after.execute(sql).fetchall()
        assert after.execute("""
            SELECT count(*) FROM rejection_audit
            WHERE source_file='observations.csv' AND reason_code='MISSING_REQUIRED_FIELD'
        """).fetchone()[0] == 1
        assert after.execute("SELECT count(*) FROM patients").fetchone()[0] == len(patients) - 1
