"""Read-only aggregate queries over an operator-selected protected snapshot."""

import argparse
import json
import math
import re
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import duckdb

from .privacy import FIELDS, release_patient_count
from .vocabulary import INGREDIENT_CODES, NUMERIC_UNITS

UNITS = {code: unit for unit, codes in NUMERIC_UNITS.items() for code in codes.split()}
OPERATORS = ("<", "<=", "=", ">=", ">")


class ResearchError(ValueError):
    """Safe to display to a researcher."""


@dataclass(frozen=True, slots=True)
class ResearchQuery:
    diagnosis: str | None = None
    medication_code: str | None = None
    generic_name: str | None = None
    observation: str | None = None
    operator: Literal["<", "<=", "=", ">=", ">"] | None = None
    threshold: float | None = None
    unit: str | None = None
    minimum_age: int | None = None
    after_first_start: bool = False

    def __post_init__(self) -> None:
        invalid = ResearchError("Invalid research filters.")
        for code in (self.diagnosis, self.medication_code):
            if code is not None and (type(code) is not str or not re.fullmatch("[0-9]{1,18}", code)):
                raise invalid
        if self.generic_name is not None and (
            type(self.generic_name) is not str or self.generic_name not in INGREDIENT_CODES
            or self.medication_code is not None
        ):
            raise invalid
        if self.observation is not None and (
            type(self.observation) is not str
            or not re.fullmatch(r"[0-9]{1,18}(-[0-9])?|DALY|QALY|QOLS", self.observation)
        ):
            raise invalid
        medication = self.generic_name or self.medication_code
        if not any((self.diagnosis, medication, self.observation)):
            raise invalid
        if self.minimum_age is not None and (
            not medication or type(self.minimum_age) is not int or not 0 <= self.minimum_age <= 9999
        ):
            raise invalid
        if type(self.after_first_start) is not bool or (
            self.after_first_start and not (medication and self.observation)
        ):
            raise invalid
        if self.unit is not None and (
            type(self.unit) is not str or self.unit != UNITS.get(self.observation)
        ):
            raise invalid
        if self.operator is not None or self.threshold is not None:
            if (type(self.operator) is not str or self.operator not in OPERATORS
                    or self.unit is None or type(self.threshold) not in (float, int)):
                raise invalid
            try:
                if not math.isfinite(self.threshold):
                    raise invalid
                if type(self.threshold) is int and int(float(self.threshold)) != self.threshold:
                    raise invalid
            except OverflowError:
                raise invalid from None


MANDATORY = ResearchQuery(
    diagnosis="44054006", generic_name="metformin", observation="4548-4",
    operator=">", threshold=5.7, unit="%", minimum_age=18, after_first_start=True,
)


def _statement(q: ResearchQuery) -> tuple[str, list]:
    params = []
    source = "main.patients p"
    conditions = []
    if q.generic_name or q.medication_code:
        field = "generic_name" if q.generic_name else "code"
        source += f""" JOIN (
            SELECT patient_token, min(start) AS first_day FROM main.medications
            WHERE {field} = ? GROUP BY patient_token
        ) m USING (patient_token)"""
        params.append(q.generic_name or q.medication_code)
    if q.minimum_age is not None:
        conditions.append("""year(m.first_day) - year(p.birthdate) -
            CAST(strftime(m.first_day, '%m%d') < strftime(p.birthdate, '%m%d') AS INT) >= ?""")
        params.append(q.minimum_age)
    if q.diagnosis:
        conditions.append("""EXISTS (FROM main.conditions d
            WHERE d.patient_token=p.patient_token AND d.code=?)""")
        params.append(q.diagnosis)
    if q.observation:
        lab = ["o.patient_token=p.patient_token", "o.code=?"]
        params.append(q.observation)
        if q.unit is not None:
            lab.append("o.units=?")
            params.append(q.unit)
        if q.operator is not None:
            lab.append(f"isfinite(o.numeric_value) AND o.numeric_value {q.operator} ?")
            params.append(float(q.threshold))
        if q.after_first_start:
            lab.append("o.date > m.first_day")
        conditions.append("EXISTS (FROM main.observations o WHERE " + " AND ".join(lab) + ")")
    sql = "SELECT count(DISTINCT p.patient_token) FROM " + source
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    return sql, params


def _check_schema(db: duckdb.DuckDBPyConnection) -> None:
    tables = db.execute("""
        SELECT table_schema, table_name, table_type FROM information_schema.tables
        WHERE table_catalog=current_database()
    """).fetchall()
    expected = {*FIELDS, "ingestion_stats", "normalization_stats", "rejection_audit"}
    error = ResearchError("Protected database unavailable or incompatible.")
    if set(tables) != {("main", name, "BASE TABLE") for name in expected}:
        raise error
    if db.execute("""
        SELECT EXISTS (FROM duckdb_functions() WHERE database_name=current_database())
            OR EXISTS (FROM duckdb_sequences() WHERE database_name=current_database())
    """).fetchone()[0]:
        raise error
    for table, fields in FIELDS.items():
        actual = db.execute(f"DESCRIBE main.{table}").fetchall()
        columns = ["patient_token", *fields]
        types = {"birthdate": "DATE", "start": "DATE", "date": "DATE", "numeric_value": "DOUBLE"}
        if [(row[0], row[1]) for row in actual] != [
            (name, types.get(name, "VARCHAR")) for name in columns
        ]:
            raise error


@contextmanager
def protected_connection(database: Path) -> Iterator[duckdb.DuckDBPyConnection]:
    """Operator-only access to a schema-checked local snapshot."""
    try:
        with duckdb.connect(str(database.resolve()), read_only=True, config={
            "enable_external_access": False, "temp_directory": "",
        }) as db:
            db.execute("SET enable_progress_bar=false")
            _check_schema(db)
            yield db
    except (duckdb.Error, OSError):
        raise ResearchError("Protected database unavailable or incompatible.") from None


def run_query(database: Path, query: ResearchQuery = MANDATORY) -> dict[str, int | bool | None]:
    """Return only the released count. The database path is operator configuration."""
    if type(query) is not ResearchQuery:
        raise ResearchError("Invalid research filters.")
    query.__post_init__()
    sql, params = _statement(query)
    with protected_connection(database) as db:
        return release_patient_count(db.execute(sql, params).fetchone()[0])


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the mandatory aggregate research query.")
    parser.add_argument("--database", required=True, type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(run_query(args.database)))
    except ResearchError as error:
        parser.exit(1, f"{error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

