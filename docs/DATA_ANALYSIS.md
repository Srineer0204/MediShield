# Clinical CSV profile

**Phase 1 • 27 December 2026**  
The four synthetic files under `data/coherent-clinical-data-csv/` contain **1,891,032 records**. The most important decisions before ingestion concern exact observation duplicates, reversed medication intervals and units that vary within a lab code.

## Method and coverage

Python 3.14.7 and DuckDB 2.0.1 read each complete CSV into memory with headers and `all_varchar=True`. Treating codes and dates as strings preserved their spelling. Counts exclude headers. A second CSV count pass confirmed the totals. No records were rewritten, removed or linked into a research cohort.

| File | Columns | Rows | Distinct patient keys | Extra exact copies | Unmatched references |
| --- | ---: | ---: | ---: | ---: | ---: |
| patients.csv | 25 | 3,539 | 3,539 | 0 | n/a |
| conditions.csv | 6 | 35,874 | 3,535 | 0 | 0 |
| medications.csv | 13 | 371,210 | 3,447 | 0 | 0 |
| observations.csv | 8 | 1,480,409 | 3,539 | 1,249 | 0 |

The patient key is `patients.Id`. Each event table was checked with an anti join on `PATIENT = Id`. Every patient key was populated and unique in patients. Duplicate counts equal total rows minus distinct full rows across every parsed column. Observations contained 1,249 pairs (2,498 rows), leaving 1,479,160 distinct rows. This check does not identify clinically equivalent records with different field values.

## Schema and missing fields

Column names below follow header order. Counts include SQL NULL and fields empty after trimming spaces. **Every unlisted field had zero missing values** under this definition. Literal strings such as `null` require a separate check.

| File | Columns | Missing fields and row counts |
| --- | --- | --- |
| patients | Id, BIRTHDATE, DEATHDATE, SSN, DRIVERS, PASSPORT, PREFIX, FIRST, LAST, SUFFIX, MAIDEN, MARITAL, RACE, ETHNICITY, GENDER, BIRTHPLACE, ADDRESS, CITY, STATE, COUNTY, ZIP, LAT, LON, HEALTHCARE_EXPENSES, HEALTHCARE_COVERAGE | DEATHDATE 2,000 · DRIVERS 55 · PASSPORT 104 · PREFIX 60 · SUFFIX 3,477 · MAIDEN 2,424 · MARITAL 292 · ZIP 1,660 |
| conditions | START, STOP, PATIENT, ENCOUNTER, CODE, DESCRIPTION | STOP 22,007 |
| medications | START, STOP, PATIENT, PAYER, ENCOUNTER, CODE, DESCRIPTION, BASE_COST, PAYER_COVERAGE, DISPENSES, TOTALCOST, REASONCODE, REASONDESCRIPTION | STOP 11,819 · REASONCODE 83,270 · REASONDESCRIPTION 83,270 |
| observations | DATE, PATIENT, ENCOUNTER, CODE, DESCRIPTION, VALUE, UNITS, TYPE | ENCOUNTER 69,531 · UNITS 51,831 |

## Calendar checks

| Fields | Observed format | Populated rows per field |
| --- | --- | --- |
| patients BIRTHDATE, DEATHDATE | YYYY-MM-DD | 3,539 and 1,539 |
| conditions START, STOP | YYYY-MM-DD | 35,874 and 13,867 |
| medications START, STOP | YYYY-MM-DDTHH:MM:SSZ | 371,210 and 359,391 |
| observations DATE | YYYY-MM-DDTHH:MM:SSZ | 1,480,409 |

All populated date prefixes parsed as calendar dates. All timestamps passed full format parsing. No condition stopped before its start. **70 medication rows** stopped on an earlier calendar day than their start. None of those rows matched the metformin description search. An absent STOP leaves the end unknown.

## Medication descriptions and diagnosis

There were 161 medication codes and 164 distinct descriptions. Three codes had multiple descriptions. No description mapped to multiple codes in this snapshot. Descriptions include strength, salt, release duration, dosage form, inconsistent capitalization and spacing, and sometimes a bracketed brand.

| Source description | Medication rows |
| --- | ---: |
| lisinopril 10 MG Oral Tablet | 51,133 |
| Hydrochlorothiazide 25 MG Oral Tablet | 41,477 |
| amLODIPine 2.5 MG Oral Tablet | 39,819 |
| 24 HR Metformin hydrochloride 500 MG Extended Release Oral Tablet | 28,065 |

A case-insensitive search for `metformin` found one description and one code. Conditions contained 382 rows with SNOMED `44054006`. These are separate event counts. A description search alone cannot establish coverage of brand-only or combination medications in new inputs.

## Observations and units

All 1,372,101 numeric rows had units and values parseable as doubles. Among 108,308 text rows, 51,831 had blank units and a further 1,539 contained the literal string `null`. Across both types there were 39 distinct nonblank unit strings including that token.

| Unit | Rows | Unit | Rows |
| --- | ---: | --- | ---: |
| mg/dL | 356,301 | mmol/L | 181,562 |
| mm[Hg] | 108,878 | {score} | 98,191 |
| /min | 92,850 | kg | 70,730 |
| {nominal} | 59,891 | % | 54,048 |
| g/dL | 52,176 | cm | 46,947 |

All **31,234** observations with LOINC `4548-4` had type `numeric`, unit `%` and a finite numeric value. Five codes had multiple nonblank unit strings. The counts below cover all rows for each code.

| Code | Observed units | Rows |
| --- | --- | ---: |
| 10834-0 | g/L, g/dL | 12,783 |
| 1742-6 | U/L, [iU]/L | 14,584 |
| 1920-8 | U/L, [iU]/L | 14,584 |
| 33914-3 | mL/min, mL/min/{1.73_m2} | 31,804 |
| 6768-6 | U/L, [iU]/L | 14,584 |

## Proposed handling for the next phase

- Assign a stable source file label and record ordinal before filtering. Reconcile accepted and rejected totals per file. Log each removed copy with its own reference and reason. Keep one deterministic representative per exact duplicate group.
- Validate the full source format, then use the written date prefix without timezone conversion. Flag reversed intervals and retain valid starts for first-exposure logic. Preserve optional blanks. Audit malformed required dates, missing required keys and unknown references individually.
- Normalize casing and whitespace, then use a reviewed medication code and ingredient mapping. Preserve combination ingredients. Flag ambiguous matches for review.
- Treat blank and literal `null` units as missing for text observations. Validate numeric units by code. Review conversion factors before combining results, especially where one unit includes a body surface area adjustment. Require `%` for the HbA1c filter.
- Derive age eligibility internally using birth date and first exposure. Keep raw linkage keys and personal fields outside researcher outputs. Apply the patient-count threshold before releasing any cohort result.

These counts describe source quality before normalization. They do not measure the impact of applying the proposed rules.
