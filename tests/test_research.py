"""Independent reference and disclosure-safe comparisons on small synthetic snapshots."""

import json
import math
from datetime import date, timedelta
from pathlib import Path

import duckdb
import pytest

from medishield.research import MANDATORY, ResearchError, ResearchQuery, run_query


def reference(db: duckdb.DuckDBPyConnection) -> int:
    """Trusted local verification only. Do not log or return intermediate sets."""
    births = dict(db.execute("SELECT patient_token,birthdate FROM patients").fetchall())
    diagnosed = {p for p, code in db.execute("SELECT patient_token,code FROM conditions").fetchall()
                 if code == "44054006"}
    first = {}
    for patient, name, start in db.execute(
        "SELECT patient_token,generic_name,start FROM medications"
    ).fetchall():
        if name == "metformin" and (patient not in first or start < first[patient]):
            first[patient] = start
    eligible = set()
    for patient, birth in births.items():
        if patient not in diagnosed or patient not in first:
            continue
        try:
            birthday = birth.replace(year=birth.year + 18)
        except ValueError:
            birthday = date(birth.year + 18, 3, 1)
        if first[patient] >= birthday:
            eligible.add(patient)
    matches = set()
    result = db.execute("SELECT patient_token,code,date,numeric_value,units FROM observations")
    while rows := result.fetchmany(8192):
        for patient, code, day, value, unit in rows:
            if (patient in eligible and code == "4548-4" and unit == "%" and value is not None
                    and math.isfinite(value) and value > 5.7 and day > first[patient]):
                matches.add(patient)
    return len(matches)


def snapshot(path: Path, count: int = 10) -> None:
    with duckdb.connect(str(path)) as db:
        for name, fields in {
            "patients": "birthdate DATE",
            "conditions": "code VARCHAR, start DATE",
            "medications": "code VARCHAR, generic_name VARCHAR, start DATE",
            "observations": "code VARCHAR, date DATE, numeric_value DOUBLE, units VARCHAR",
        }.items():
            db.execute(f"CREATE TABLE {name}(patient_token VARCHAR, {fields})")
        for table in ("ingestion_stats", "normalization_stats", "rejection_audit"):
            db.execute(f"CREATE TABLE {table}(placeholder INT)")
        for i in range(count):
            add_case(db, str(i), "exact")


def add_case(db: duckdb.DuckDBPyConnection, key: str, case: str) -> None:
    birth = date(2000, 2, 29)
    start = date(2018, 2, 28) if case in ("young", "later_adult") else date(2018, 3, 1)
    if case == "exact":
        birth = date(2000, 3, 1)
    if case == "leap_day":
        start = date(2020, 2, 29)
    db.execute("INSERT INTO patients VALUES (?,?)", [key, birth])
    for _ in range(2):
        if case != "no_diagnosis":
            db.execute("INSERT INTO conditions VALUES (?,?,?)", [
                key, "44054006", start + timedelta(days=-1 if case == "prior_dx" else 1)
            ])
        if case != "no_drug":
            db.execute("INSERT INTO medications VALUES (?,?,?,?)", [key, "860975", "metformin", start])
        if case in ("later_adult", "second_after_lab"):
            db.execute("INSERT INTO medications VALUES (?,?,?,?)", [
                key, "860975", "metformin", start + timedelta(days=1 if case == "later_adult" else 5)
            ])
        if case != "no_lab":
            db.execute("INSERT INTO observations VALUES (?,?,?,?,?)", [
                key, "4544-3" if case == "wrong_code" else "4548-4",
                start + timedelta(days={"same_day": 0, "prior_lab": -1, "later_adult": 2}.get(case, 1)),
                {"equal": 5.7, "below": 5.6, "nan": float("nan")}.get(case, 5.8),
                "mmol/mol" if case == "wrong_unit" else "%",
            ])


@pytest.mark.parametrize("case,eligible", [
    ("exact", True), ("leap_march", True), ("prior_dx", True), ("young", False),
    ("later_adult", False), ("no_diagnosis", False), ("no_drug", False), ("no_lab", False),
    ("same_day", False), ("prior_lab", False), ("wrong_code", False), ("wrong_unit", False),
    ("equal", False), ("below", False), ("nan", False),
    ("leap_day", True), ("second_after_lab", True),
])
def test_reference_boundaries(tmp_path: Path, case: str, eligible: bool) -> None:
    path = tmp_path / "research.duckdb"
    snapshot(path)
    with duckdb.connect(str(path)) as db:
        add_case(db, "candidate", case)
        expected = reference(db)
    assert expected == 10 + eligible
    assert run_query(path) == {"suppressed": False, "count": expected}


@pytest.mark.parametrize("count", [0, 1, 9, 10, 11])
def test_filter_combinations_and_release(tmp_path: Path, count: int) -> None:
    path = tmp_path / "research.duckdb"
    snapshot(path, count)
    expected = {"suppressed": count < 10, "count": None if count < 10 else count}
    for query in [MANDATORY, ResearchQuery(diagnosis="44054006"), ResearchQuery(medication_code="860975"),
                  ResearchQuery(generic_name="metformin"), ResearchQuery(observation="4548-4"),
                  ResearchQuery(observation="4548-4", operator=">=", threshold=5.8, unit="%")]:
        assert json.loads(json.dumps(run_query(path, query))) == expected


@pytest.mark.parametrize("kwargs", [
    {}, {"diagnosis": "1 OR 1=1"}, {"generic_name": "metformin'--"},
    {"observation": "4548-4", "unit": "mg/dL"}, {"unit": "%"}, {"minimum_age": 18},
    {"generic_name": "metformin", "medication_code": "860975"},
    {"generic_name": "metformin", "after_first_start": True},
    {"observation": "4548-4", "unit": "%", "operator": ">= 0 OR 1=", "threshold": 5},
    *[{"observation": "4548-4", "unit": "%", "operator": ">", "threshold": val}
      for val in (float("nan"), float("inf"), True, 10**400)],
])
def test_invalid_filters(kwargs: dict) -> None:
    with pytest.raises(ResearchError, match="^Invalid research filters.$"):
        ResearchQuery(**kwargs)


def test_read_only_and_invalid_database(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "research.duckdb"
    with pytest.raises(ResearchError, match="Protected database unavailable"):
        run_query(path)
    assert not path.exists()
    snapshot(path)
    with duckdb.connect(str(path)) as db:
        db.execute("CREATE TABLE raw_patients(id VARCHAR)")
    connect = duckdb.connect

    def read_only(*args, **kwargs):
        assert kwargs["read_only"] is True
        return connect(*args, **kwargs)

    monkeypatch.setattr(duckdb, "connect", read_only)
    with pytest.raises(ResearchError, match="Protected database unavailable"):
        run_query(path)

