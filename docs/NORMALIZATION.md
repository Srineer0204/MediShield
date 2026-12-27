# Phase 3 clinical normalization

The CLI stages all four files, then runs [normalization](../medishield/normalization.py) on the same memory-only DuckDB connection. The library function `ingest(config)` keeps its Phase 2 contract. Pass `normalize_clinical=True` for the combined run. All inputs must remain stable through ingestion.

## Fields and dates

| Source | Required row values | Optional clinical fields |
| --- | --- | --- |
| patients | Id, BIRTHDATE | DEATHDATE |
| conditions | PATIENT, START, CODE | STOP |
| medications | PATIENT, START, CODE, DESCRIPTION | STOP |
| observations | PATIENT, DATE, CODE, VALUE | TYPE, UNITS when unitless |

UNITS remains a required header. Numeric observations require a supported unit. Other columns, including encounter, demographic, billing and reason fields, participate in exact comparison but are optional and omitted from the normalized projection. Missing optional date columns are accepted. Codes are trimmed strings so leading zeroes survive.

Structural keys, dates, product descriptions, types and units use trimmed, case-insensitive empty, `null`, `NA` and `N/A` markers. Preserve nonempty categorical result text, including a literal `NA`. A numeric result with a missing marker is missing. Do not impute stop dates.

Validate the entire ISO-style string. Accept YYYY-MM-DD, optionally followed by T or a space, hours and minutes, optional seconds with optional fractional seconds, and optional Z or signed HHMM or HH:MM offset. Validate the calendar prefix with a DATE cast and reject year zero. Store the written calendar day without timezone arithmetic. Birth must be a valid date and death cannot precede birth. Condition and medication stops cannot precede starts. Same-day intervals are allowed regardless of clock times. No age, current-date or event-versus-death cutoffs are assumed.

## Identity, duplicate and rejection policy

Compare every parsed source field before cleaning, excluding filename and logical ordinal. A DuckDB window selects the smallest source record number per group. Identical projected events can coexist when any source field differs. Later copies are individually audited. If the representative also fails validation, its reason is audited separately. Different patient rows sharing a trimmed key invalidate every variant. All clinical references must join to a retained patient.

One primary reason per record, in precedence order:

1. `EXACT_DUPLICATE` for subsequent full copies.
2. `CONFLICTING_PATIENT_ID` for differing patient variants with one populated key.
3. `MISSING_REQUIRED_FIELD` for absent essentials or blank results.
4. `UNKNOWN_PATIENT` for an unmatched reference, including an excluded patient.
5. `INVALID_DATE` then `REVERSED_DATE_INTERVAL` for invalid or inconsistent dates.
6. Numeric missing markers, then `INVALID_NUMERIC_VALUE` for failed casts, NaN, infinity or overflow after scaling.
7. `INCOMPATIBLE_UNIT` for a missing or unsupported measurement unit or unknown numeric test. Quarantine means exclusion with an audit reference. The source CSV remains the only place to revisit the original result.

## Medications

The aggregate source review found 161 codes and 164 descriptions. [Local mappings](../medishield/vocabulary.py) group 145 codes by explicit ingredient names in the supplied descriptions. They keep combination components, remove packaging/strength and standardize salt labels to ingredient names where listed. The original code and description remain available in memory. Other than the metformin check, the source code is authoritative. This assumes the same coding system as the supplied export.

RxNorm `860975` and the source description for 24 HR metformin hydrochloride 500 mg extended-release oral tablet agreed on 28,065 records. The full-string case-insensitive rule recognizes metformin with optional hydrochloride/HCl, strength, duration, release and dosage-form tokens. An unlisted code with a matching single-ingredient description can resolve to metformin. A known different code takes precedence. A conflicting description for 860975 stays unresolved. Substrings and unreviewed combinations never trigger the flag. [DailyMed product terminology](https://www.dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=ed31c155-9876-4140-afa7-5588f66b9e49)

The most frequent source products were lisinopril 10 mg (51,133), the human insulin mixture (42,284), hydrochlorothiazide 25 mg (41,477), amlodipine 2.5 mg (39,819) and metformin (28,065). After interval validation 369,709 rows mapped and 1,431 rows across 16 codes retained a null generic name. The unresolved brand descriptions were Camila, Errin, Estrostep Fe, Jolivette, Kyleena, Levora, Liletta, Mirena, Natazia, Norinyl, NuvaRing, Ortho Tri-Cyclen, Seasonique, TriNessa, Verzenio and Yaz. They need a reviewed product crosswalk. No reversed interval involved metformin.

## Observations

Preserve codes and store numeric and text results separately. Codes in the [numeric unit contract](../medishield/vocabulary.py) always require a finite double, even when mislabeled as text. Numeric, number and quantity types also require a finite double. With no type and no known numeric rule, parseable numbers are numeric. Other results are text. Text accepts missing units, `{nominal}` or `ratio`. The official run retained all 108,308 text rows, including 51,831 blank units and 1,539 literal null units standardized to SQL NULL.

The dictionary lists the single accepted source unit by numeric code. The five mixed codes have these additional decisions:

| Code | Canonical | Official handling |
| --- | --- | --- |
| 10834-0 | g/L | Keep 12,773. Multiply 10 g/dL results by 10 because one litre has ten decilitres. [Globulin](https://loinc.org/10834-0) |
| 1742-6 | U/L | Keep 14,574. Relabel 10 [iU]/L results at unchanged magnitude. [ALT](https://loinc.org/1742-6) |
| 1920-8 | U/L | Keep 14,574. Relabel 10 [iU]/L results at unchanged magnitude. [AST](https://loinc.org/1920-8) |
| 6768-6 | U/L | Keep 14,574. Relabel 10 [iU]/L results at unchanged magnitude. [Alkaline phosphatase](https://loinc.org/6768-6) |
| 33914-3 | mL/min/{1.73_m2} | Keep 17,164. Quarantine 14,640 plain mL/min records. The unit omits indexing and the description alone cannot establish a safe conversion. [Indexed GFR](https://loinc.org/33914-3) |

IU/L and [iU]/L are handled as enzyme activity aliases only for the three listed enzyme tests. No general international-unit equivalence is assumed for other substances. Percentage codes accept percent and pct as spelling aliases. No source percentage aliases needed correction. [HbA1c 4548-4](https://loinc.org/4548-4) requires a finite percentage. Of 31,234 source rows, one exact extra copy was audited, leaving 31,233. No threshold or cohort filter ran.

## Verified combined snapshot

The official CLI completed in 12.393 seconds including ingestion and publication. All 1,891,032 records staged. Each row below satisfies staged = retained + rejected.

| File | Staged | Retained | Rejected | Extra copies | Changed | Normalization seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| patients | 3,539 | 3,539 | 0 | 0 | 0 | 0.059 |
| conditions | 35,874 | 35,874 | 0 | 0 | 0 | 0.177 |
| medications | 371,210 | 371,140 | 70 | 0 | 371,140 | 1.137 |
| observations | 1,480,409 | 1,464,520 | 15,889 | 1,249 | 1,464,520 | 2.039 |

There were 1,875,073 retained records and 15,959 audited removals. All removals were reversed medication intervals, exact observation copies or incompatible GFR units. All other primary rejection counts were zero. Source metformin and HbA1c frequencies and the duplicate and interval counts matched Phase 1.

`normalization_stats.changed_count` counts distinct retained rows with a timestamp reduced to a date, a mapped ingredient or a changed unit. Parsing an already canonical date or number and ordinary field trimming alone do not count. Date, mapped, unmapped and unit counts overlap. All retained medications and observations had timestamps. The 1,579 unit changes comprise 1,539 literal nulls, 30 enzyme aliases and 10 globulin conversions. Per-file durations cover processing through creation of the normalized table, excluding shared rule setup and publication.

## Privacy boundary

`normalized_patients`, `normalized_conditions`, `normalized_medications` and `normalized_observations` are temporary and contain original linkage keys. Only the fixed operational tables are copied to the report transaction. Audit rows contain a source label, record ordinal, reason code, static explanation and stage. Restrict these operational files to operators. They are linkable to source records by anyone with CSV access. No pseudonymization or researcher release occurs here. Phase 4 must replace keys, minimize fields and validate disclosure controls before writing clinical data.
