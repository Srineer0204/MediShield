"""Run from the project root with python -m scripts.verify_synthetic."""

import hmac
import os
import subprocess
import sys
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from medishield.keys import KEY_FILE, KEY_VARIABLE, load_key
from medishield.research import MANDATORY, protected_connection, run_query


def verify(folder: Path) -> None:
    inputs = folder / "alternate input"
    inputs.mkdir()
    database = folder / "demo.duckdb"
    people = [uuid4().hex for _ in range(10)]
    files = {
        "patients": ["Id,BIRTHDATE"],
        "conditions": ["PATIENT,START,CODE"],
        "medications": ["PATIENT,START,CODE,DESCRIPTION"],
        "observations": ["PATIENT,DATE,CODE,VALUE,UNITS,TYPE"],
    }
    for person in people:
        files["patients"].append(f"{person},1980-01-01")
        files["conditions"].append(f"{person},2020-01-01,44054006")
        files["medications"].append(f"{person},2021-01-01,860975,Metformin")
        value = 7.1 if person == people[0] else 6.2
        files["observations"].append(f"{person},2021-01-02,4548-4,{value},%,numeric")
    files["observations"].append(f"{people[0]},2021-01-03,4548-4,6.2,kg,numeric")
    files["medications"].append(f"{people[0]},2021-02-30,860975,Metformin")
    files["conditions"].append(f"{uuid4().hex},2020-01-01,44054006")
    for name, rows in files.items():
        (inputs / f"{name}.csv").write_text("\n".join(rows) + "\n", encoding="utf8")

    env = os.environ.copy()
    env.pop(KEY_VARIABLE, None)
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1])
    run = subprocess.run(
        [sys.executable, "-B", "-m", "medishield", "--input-dir", str(inputs),
         "--database", str(database), "--init-key"],
        cwd=folder, env=env, capture_output=True,
    )
    if run.returncode:
        raise RuntimeError("Synthetic CLI failed.")
    with protected_connection(database) as db:
        if dict(db.execute("SELECT source_file, staged_count FROM ingestion_stats").fetchall()) != {
            f"{name}.csv": len(rows) - 1 for name, rows in files.items()
        }:
            raise RuntimeError("Unexpected staging totals.")
        reasons = db.execute("""
            SELECT source_file, reason_code, count(*) FROM rejection_audit
            WHERE stage='normalization' GROUP BY ALL ORDER BY source_file
        """).fetchall()
        if reasons != [("conditions.csv", "UNKNOWN_PATIENT", 1),
                       ("medications.csv", "INVALID_DATE", 1),
                       ("observations.csv", "INCOMPATIBLE_UNIT", 1)]:
            raise RuntimeError("Unexpected synthetic rejection audit.")
        if db.execute("SELECT count(*) FROM rejection_audit").fetchone()[0] != len(reasons):
            raise RuntimeError("Unexpected extra rejection.")
        for table in files:
            if db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] != len(people):
                raise RuntimeError("Unexpected retained volume.")
        key = load_key(folder / KEY_FILE)
        tokens = [hmac.digest(key, b"medishield:v1:patient\0" + p.encode(), "sha256").hex()
                  for p in people]
        if not db.execute(
            "SELECT count(DISTINCT patient_token) FROM patients "
            "WHERE patient_token IN (SELECT unnest(?))", [tokens]
        ).fetchone()[0] == len(people):
            raise RuntimeError("Synthetic linkage check failed.")
    for source, reason, _ in reasons:
        print(source, reason)
    for query, expected in [(MANDATORY, {"suppressed": False, "count": len(people)}),
                            (replace(MANDATORY, threshold=7.0), {"suppressed": True, "count": None})]:
        result = run_query(database, query)
        if result != expected:
            raise RuntimeError("Unexpected synthetic release.")
        print("Synthetic aggregate", result)


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        verify(Path(directory))
