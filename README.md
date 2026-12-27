# MediShield

**Privacy-First Clinical Intelligence**  
Built for Dumroo Hackathon 2026 · Problem 3 · Mini Clinical Data Platform

MediShield aims to let researchers query aggregate clinical data while protecting patient identities. Phase 2 validates and stages the four CSVs in memory and saves an ingestion report. Clinical normalization, pseudonymization, aggregate queries and the dashboard are planned for later phases. See the [Phase 1 profile](docs/DATA_ANALYSIS.md) for source quality findings.

## Local setup

From the project root on Windows 11, use Python 3.14 and the existing virtual environment. If starting from a fresh checkout, create the environment once with `py -3.14 -m venv .venv`.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

Place the four original files together in a local directory. Keep data, databases and secrets out of Git.

## Run ingestion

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

Additional columns stay in memory. Header names must be unique ignoring case, begin with a letter or underscore and contain only ASCII letters, digits and underscores. MediShield reserves `source_file`, `record_number` and `ordinality`. This phase checks column presence. Missing field values and clinical validity are Phase 3 work.

### Processing and audit

1. Python's strict CSV reader independently checks logical record counts and field widths. DuckDB bulk-loads the data as strings using a single ordered CSV scanner per file. All four staging tables share one in-memory connection with disk spilling disabled.
2. Logical record numbers start at 1 after the header. A quoted multiline field belongs to one record. For too few or too many fields, both parsers must agree on the rejected positions. Each bad record gets one `CSV_FIELD_COUNT` audit entry. Accepted records keep their original numbers, including gaps.
3. Each file must satisfy `source_count = staged_count + rejected_count`. The command reports `staged` or `staged_with_rejections` and returns 0 on successful publication. Unsafe parsing, such as an unclosed quote or skipped blank record, a schema error, failed reconciliation or a storage failure returns 1 with a sanitized error. Failed runs publish no new statistics or audit rows. The previous completed snapshot remains available.
4. A transaction replaces `ingestion_stats` and `rejection_audit` together. Statistics contain the source filename, counts, processing seconds and status. The audit contains only the fixed filename, logical record number, reason code, safe description and stage. Raw staging and DuckDB parser diagnostics disappear when the connection closes. Phase 3 will need to normalize in that same session before it closes.

This design requires enough memory for the combined staging tables and parser workspace. The independent structural scan adds a second read of each input. Parser disagreements fail the run, including some inputs with inconsistent line endings. Keep the report database local. Its operational counts are for ingestion verification. Researcher access and the minimum cohort size rule belong to the future query layer.

### Verification

```powershell
.\.venv\Scripts\python.exe -m pytest -q --tb=short
```

The synthetic suite passed all 11 cases. It covers successful staging, missing files and columns, duplicate or reserved headers, wrong field counts, quoted newlines, privacy, skipped records, unclosed quotes, reconciliation, reruns and transaction rollback.

The second official run took **8.277 seconds** including publication. The file durations below cover structural checks, parsing, staging and reconciliation. All four counts matched Phase 1.

| Source | Source rows | Staged | Rejected | Seconds | Status |
| --- | ---: | ---: | ---: | ---: | --- |
| patients.csv | 3,539 | 3,539 | 0 | 0.087 | staged |
| conditions.csv | 35,874 | 35,874 | 0 | 0.182 | staged |
| medications.csv | 371,210 | 371,210 | 0 | 2.222 | staged |
| observations.csv | 1,480,409 | 1,480,409 | 0 | 5.544 | staged |

Zero parser rejections still leaves the 1,249 extra observation copies and 70 reversed medication intervals described in Phase 1. The approved Phase 3 rule rejects medication stops before starts, superseding the earlier proposal to keep those starts. Phase 3 will retain one exact copy, audit every removal, reject invalid required dates, missing required fields and unknown patients, keep missing optional values as null, preserve written calendar dates, normalize blank and literal null units where appropriate, and quarantine incompatible units without a verified conversion.

## Research goal

Count distinct adults at their first metformin start who have type 2 diabetes recorded at any time and a subsequent HbA1c above 5.7% on a later calendar day. The release threshold is 10 patients.

## Project layout

- `medishield/` contains the command entry point, configuration, database management and ingestion.
- `tests/` contains synthetic pytest checks. `dashboard/` reserves the Streamlit interface.
- `docs/` contains dataset findings and future rule documentation.

See [project requirements](AGENTS.md) and the [AI usage log](AI_LOG.md).
