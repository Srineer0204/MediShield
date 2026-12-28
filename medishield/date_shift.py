"""Choose calendar-safe displacements in the non-spilling processing session."""

import hmac
from datetime import date, timedelta

from duckdb import DuckDBPyConnection

LIMIT = 365


def completed_years(birth: date, start: date) -> int:
    """Match the research month/day rule, including March 1 for leap birthdays."""
    return start.year - birth.year - ((start.month, start.day) < (birth.month, birth.day))


def choose_days(
    key: bytes, identifier: str, birth: date, starts: list[date],
    earliest: date, latest: date,
) -> int:
    """Try every nonzero candidate, falling back to identity only if necessary."""
    message = b"medishield:v1:date-shift\x00" + identifier.encode("utf-8")
    digest = hmac.digest(key, message, "sha256")
    first = int.from_bytes(digest[:8], "big") % (2 * LIMIT)
    direction = 1 if digest[8] & 1 else -1
    lower = (date.min - earliest).days
    upper = (date.max - latest).days
    ages = [(day, completed_years(birth, day)) for day in starts]
    for step in range(2 * LIMIT):
        days = (first + direction * step) % (2 * LIMIT) - LIMIT
        if days >= 0:
            days += 1
        if lower <= days <= upper:
            delta = timedelta(days=days)
            if all(completed_years(birth + delta, day + delta) == age for day, age in ages):
                return days
    return 0


def prepare_shifts(db: DuckDBPyConnection, key: bytes) -> None:
    """Only the extrema and distinct medication dates are needed per patient."""
    rows = db.execute("""
        WITH events AS (
            SELECT id, birthdate AS day FROM normalized_patients
            UNION ALL SELECT patient, start FROM normalized_conditions
            UNION ALL SELECT patient, start FROM normalized_medications
            UNION ALL SELECT patient, date FROM normalized_observations
        ), bounds AS (
            SELECT id, min(day) AS earliest, max(day) AS latest FROM events GROUP BY id
        ), starts AS (
            SELECT patient AS id, list(DISTINCT start) FILTER (start IS NOT NULL) AS days
            FROM normalized_medications GROUP BY patient
        )
        SELECT id, birthdate, days, earliest, latest
        FROM normalized_patients JOIN bounds USING (id) LEFT JOIN starts USING (id)
    """).fetchall()
    db.execute("CREATE TEMP TABLE shifts(id VARCHAR PRIMARY KEY, days INTEGER NOT NULL)")
    if rows:
        db.executemany("INSERT INTO shifts VALUES (?, ?)", [
            (identifier, choose_days(key, identifier, birth, starts or [], earliest, latest))
            for identifier, birth, starts, earliest, latest in rows
        ])
