# Aggregate clinical research

**66 distinct patients** in the verified official protected snapshot qualified. A measured local call took **0.1951 seconds**, including opening the file read-only, checking the schema, running the aggregate and applying the release policy. Timing is operator verification information and varies by machine and cache state.

## Mandatory cohort

Start with each patient's earliest retained medication start whose normalized generic ingredient is exactly `metformin`. This uses the Phase 3 mapping, including recognized product variants. Compute completed years by subtracting birth year from treatment year and subtracting one if the treatment month/day precedes the birth month/day. Include the eighteenth birthday. For a February 29 birth in a non-leap year, the birthday boundary is March 1.

Require at least one condition with SNOMED `44054006` at any time, including after treatment. Require at least one LOINC `4548-4` observation with canonical unit `%`, a finite numeric value strictly greater than 5.7, and a written calendar date strictly after that first start. A same-day measurement or a value equal to 5.7 cannot qualify. Repeated events cannot increase the patient count. Eligibility is evaluated at first treatment even if a later prescription occurs in adulthood.

## Run locally

Use the existing protected database from Phase 4, selected by the operator. The command emits only the released JSON object.

```powershell
.\.venv\Scripts\python.exe -m medishield.research --database .\outputs\phase4.duckdb
```

## Reusable interface

```python
from pathlib import Path
from medishield.research import ResearchQuery, run_query

snapshot = Path("outputs/phase4.duckdb")
result = run_query(snapshot, ResearchQuery(
    observation="4548-4", operator=">", threshold=5.7, unit="%"
))
```

All supplied filters are ANDed. At least one diagnosis, medication or observation selector is required. Codes are strings so leading zeroes are preserved.

| Option | Contract |
| --- | --- |
| diagnosis | Numeric diagnosis code of up to 18 digits. No date restriction. |
| medication_code or generic_name | Choose one numeric product code or one exact normalized generic name from the local vocabulary. The earliest matching start anchors both age and timing. |
| observation | Numeric code, optional hyphen plus check digit, or an approved DALY, QALY or QOLS label. A code-only query can match a categorical event. |
| operator, threshold, unit | Numeric comparisons require all three and an observation code. Operators are <, <=, =, >= and >. Supply a finite threshold and the canonical unit for that code. Integer thresholds must be exactly representable as doubles. A unit alone can restrict observations of a selected code. |
| minimum_age | Inclusive minimum completed years at first matching medication start. An integer from 0 to 9999. |
| after_first_start | Boolean. True requires both medication and observation selectors. The same observation must satisfy the lab filters and the strict later-day condition. |

Three separately released official examples were diagnosis `44054006` alone (**382**), generic medication `metformin` alone (**215**) and HbA1c above 5.7% alone (**1,400**).

## Trust and release boundary

The operator supplies a trusted local Phase 4 file. The engine checks the seven expected base tables and the exact clinical column names and types, and rejects database-defined functions and sequences. Schema validation is a compatibility check, not proof of provenance. Reads use a read-only connection with external access and disk spilling disabled. No query reads audit entries. Parameters carry filter values. Only fixed SQL fragments and an allowlisted comparison operator are selected by the model. Invalid input and database failures produce fixed errors.

Every research filter goes through `run_query`, which counts distinct patients and immediately applies `release_patient_count`. Results for zero through nine patients have the identical structure `{"suppressed": true, "count": null}`. Charts, API handlers and exports must consume this released object only. No exact intermediate counts, percentages, timings or row data are included. The file, key management and operator reports belong outside the public interface.

Repeated or overlapping released counts can still reveal small subgroups by subtraction. Access control, query history, complementary suppression and privacy budgets are future controls. The query engine inherits the snapshot's coverage, including unresolved medication names and quarantined observations. [Privacy limitations](PRIVACY.md)

## Verification

An independent Python reference reads the protected clinical projections locally, scans matching starts for the minimum, computes an eighteenth birthday by date replacement, and accumulates qualifying patients in a set. It agreed with SQL on the official snapshot. It printed no identifiers or intermediate counts. Synthetic tests compare each boundary against that reference with ten eligible background patients so suppression cannot mask an off-by-one error. Separate cases verify the release boundary directly, validate inputs and serialization, and exercise missing, incompatible and read-only databases.
