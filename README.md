# MediShield

**Privacy-First Clinical Intelligence**  
Built for Dumroo Hackathon 2026 · Problem 3 · Mini Clinical Data Platform

MediShield aims to let researchers query aggregate clinical data while protecting patient identities. Phase 3 validates, stages and normalizes four CSVs in memory. The local output holds operational statistics and a rejection audit. See the [source profile](docs/DATA_ANALYSIS.md) and [normalization rules and findings](docs/NORMALIZATION.md).

## Local setup

From the project root on Windows 11, use Python 3.14 and the existing virtual environment. If starting from a fresh checkout, create the environment once with `py -3.14 -m venv .venv`.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

Place the four original files together in a local directory. Keep data, databases and secrets out of Git.

## Run ingestion and normalization

```powershell
.\.venv\Scripts\python.exe -m medishield --input-dir .\data\coherent-clinical-data-csv
```

Use `--input-dir` to select another folder. Add `--database .\outputs\run.duckdb` to change the default `outputs/medishield.duckdb`. Use a dedicated local `.duckdb` or `.db` file. Paths are relative to the working directory unless specified otherwise. Keep inputs stable during both reads.

The command validates all headers before staging. Supply UTF-8, comma-delimited files with a header, consistent line endings and double quotes for fields containing commas or newlines. A UTF-8 BOM is accepted. Header order and case can vary.

| Filename | Minimum required columns |
| --- | --- |
| patients.csv | Id, BIRTHDATE |
| conditions.csv | PATIENT, START, CODE |
| medications.csv | PATIENT, START, CODE, DESCRIPTION |
| observations.csv | PATIENT, DATE, CODE, VALUE, UNITS |

Additional columns stay in memory. Header names must be unique ignoring case, begin with a letter or underscore and contain only ASCII letters, digits and underscores. MediShield reserves `source_file`, `record_number` and `ordinality`. The [field rules](docs/NORMALIZATION.md) distinguish required row values from optional fields.

### Processing and audit

1. Python's strict CSV reader independently checks logical record counts and field widths. DuckDB bulk-loads the data as strings using a single ordered CSV scanner per file. All four staging tables share one in-memory connection with disk spilling disabled.
2. Logical record numbers start at 1 after the header. A quoted multiline field belongs to one record. For too few or too many fields, both parsers must agree on the rejected positions. Each bad record gets one `CSV_FIELD_COUNT` audit entry. Accepted records keep their original numbers, including gaps.
3. Each file must satisfy `source_count = staged_count + rejected_count`. The command reports `staged` or `staged_with_rejections` and returns 0 on successful publication. Unsafe parsing, such as an unclosed quote or skipped blank record, a schema error, failed reconciliation or a storage failure returns 1 with a sanitized error. Failed runs publish no new statistics or audit rows. The previous completed snapshot remains available.
4. DuckDB removes exact copies, validates patients before events, checks dates and references, maps products and standardizes results in memory. A transaction replaces `ingestion_stats`, `normalization_stats` and `rejection_audit` together. Clinical tables, original keys and raw parser diagnostics disappear when the session closes. Only static reasons and logical source references enter the audit.

This design requires enough memory for the combined staging tables and parser workspace. The independent structural scan adds a second read of each input. Parser disagreements fail the run, including some inputs with inconsistent line endings. Keep the report database local. Its operational counts are for ingestion verification. Researcher access and the minimum cohort size rule belong to the future query layer.

### Verification

```powershell
.\.venv\Scripts\python.exe -m pytest -q --tb=short
```

The combined synthetic suite passed 16 tests, including all 11 original ingestion tests. It covers parser and publication failures, duplicates, conflicting patients, dates and offsets, medication variants, numeric and categorical results, unit compatibility, privacy and reruns.

The following table records Phase 2 ingestion alone (8.277 seconds).

| Source | Source rows | Staged | Rejected | Seconds | Status |
| --- | ---: | ---: | ---: | ---: | --- |
| patients.csv | 3,539 | 3,539 | 0 | 0.087 | staged |
| conditions.csv | 35,874 | 35,874 | 0 | 0.182 | staged |
| medications.csv | 371,210 | 371,210 | 0 | 2.222 | staged |
| observations.csv | 1,480,409 | 1,480,409 | 0 | 5.544 | staged |

### Phase 3 verification

The combined run took **12.393 seconds**. Of 1,891,032 staged records, 1,875,073 were retained in memory and 15,959 were audited. The run removed 1,249 exact extra observation copies, rejected 70 reversed medication intervals and quarantined 14,640 observations missing an explicit body-surface-area adjustment. These are operational row counts. See [per-file reconciliation, medication coverage and unit decisions](docs/NORMALIZATION.md).

Run the command above for both stages. Use `ingest(config, normalize_clinical=True)` from Python. The Phase 2 call `ingest(config)` still publishes ingestion alone and clears an older normalization summary in the same transaction. Each successful run replaces the prior snapshot. Keep a dedicated output path for each snapshot you need to retain.

## Research goal

Count distinct adults at their first metformin start who have type 2 diabetes recorded at any time and a subsequent HbA1c above 5.7% on a later calendar day. The release threshold is 10 patients.

## Project layout

- `medishield/` contains the CLI, configuration, database management, ingestion, normalization and local vocabularies.
- `tests/` contains synthetic pytest checks. `dashboard/` reserves the Streamlit interface.
- `docs/` contains the source profile and clinical normalization rules.

See [project requirements](AGENTS.md) and the [AI usage log](AI_LOG.md).
