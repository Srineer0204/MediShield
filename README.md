# MediShield

**Privacy-First Clinical Intelligence**  
Built for Dumroo Hackathon 2026 · Problem 3 · Mini Clinical Data Platform

MediShield prepares pseudonymized clinical data for internal aggregate research. The CLI runs ingestion, normalization and privacy protection in one DuckDB session. See the [source profile](docs/DATA_ANALYSIS.md), [normalization rules](docs/NORMALIZATION.md) and [privacy architecture](docs/PRIVACY.md).

## Synthetic rejection demonstration

From the project root, run this self-contained check with the existing environment.

```powershell
.\.venv\Scripts\python.exe -B -m scripts.verify_synthetic
```

The script generates four temporary CSVs in an alternate folder and invokes the real CLI with `--input-dir`, `--database` and `--init-key`. Its temporary working directory and separate key isolate the run from official snapshots. It checks staging totals, protected row counts, HMAC linkage, the restricted audit and aggregate results. It removes the temporary workspace on exit. Only synthetic demonstration results and safe reason codes are printed.

| Synthetic case | Expected behavior | Observed in Phase 8.5 |
|---|---|---|
| HbA1c supplied in kilograms | Reject the incompatible unit during normalization | One observation rejected with `INCOMPATIBLE_UNIT` |
| February 30 medication start | Reject the impossible day | One medication rejected with `INVALID_DATE` |
| Condition without a matching patient | Reject the unresolved reference | One condition rejected with `UNKNOWN_PATIENT` |
| Raise the fictional lab threshold above 7% | Withhold the small group | `{"suppressed":true,"count":null}` |

The mandatory query on the same synthetic snapshot released 10 distinct patients. A failed verification exits with an error. No running service is needed.

## Local setup

From the project root on Windows 11, use Python 3.14 and the existing virtual environment. If starting from a fresh checkout, create the environment once with `py -3.14 -m venv .venv`.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

Place the four original files together in a local directory. Keep data, databases and secrets out of Git.

## Run the protected pipeline

```powershell
.\.venv\Scripts\python.exe -m medishield --input-dir .\data\coherent-clinical-data-csv --database .\outputs\phase4.duckdb --init-key
```

For first use, run from a private working directory with a new database path. On Windows, restrict its NTFS permissions to the operator before creating the key. The command above creates a random key in the ignored `.secrets/patient-hmac.key` file. For subsequent runs, omit `--init-key` and use the same working directory. Back up the key separately in protected storage. For managed deployments, inject `MEDISHIELD_HMAC_KEY` through a secret manager. Never paste a key into a command or issue report. See [key loss, rotation and environment precedence](docs/PRIVACY.md).

Use `--input-dir` for another folder and `--database` for a dedicated local database (default `outputs/medishield.duckdb`). Keep input files stable throughout the run.

### Optional shifted snapshot

Reuse the same key and source files. Choose a new output filename on a private local filesystem supporting hard links.

```powershell
.\.venv\Scripts\python.exe -B -m medishield --input-dir .\data\coherent-clinical-data-csv --database .\outputs\shifted.duckdb --shift-dates
```

With this flag the default destination is `outputs/shifted.duckdb`. Existing destinations are refused. Without the flag, publication keeps original calendar dates. Shifting preserves intervals and completed age at every medication start. Absolute dates and cross-patient comparisons can change. See [selection, fallback and linkage risks](docs/PRIVACY.md#optional-date-shifting).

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
4. DuckDB normalizes the staged records, then links each approved clinical projection through a temporary HMAC mapping. A single transaction publishes the four minimized clinical tables and three restricted operational tables after validation.

This design requires enough memory for the combined staging tables and parser workspace. The independent structural scan adds a second read of each input. Parser disagreements fail the run, including some inputs with inconsistent line endings. Keep the report database local. Its operational counts are for ingestion verification. The pipeline CLI reports completion time only. Exact reconciliation counts and rejection reasons stay in restricted operator tables. The research engine applies the minimum cohort size before the API returns a result to Streamlit.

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

The library retains its earlier modes. Use `ingest(config)` for staging reports, `ingest(config, normalize_clinical=True)` for normalization reports and `ingest(config, protect_clinical=True)` for a protected database. Use separate paths for restricted datasets and reports.

### Phase 4 verification

The protected official run took **14.974 seconds** with the existing key. Read-only verification confirmed 3,539 patients, 35,874 conditions, 371,140 medications and 1,464,520 observations. All 30 automated cases passed, including suppression boundaries, reruns, key changes, safe failures and rollback. Only operators may access this database or verification output.

## Local aggregate API

Start the FastAPI server from the project root with the existing protected snapshot:

```powershell
$env:MEDISHIELD_DATABASE = ".\outputs\phase4.duckdb"
.\.venv\Scripts\python.exe -m uvicorn medishield.api:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log --no-proxy-headers
```

Open [Swagger UI](http://127.0.0.1:8000/docs) and [OpenAPI JSON](http://127.0.0.1:8000/openapi.json). See the [seven endpoints, filter examples and deployment limits](docs/API.md). The local smoke test verified all four Phase 5 examples through the API. The combined suite passed 91 tests. Keep this unauthenticated development server on loopback. Repeated overlapping queries can reveal small groups even with suppression.

## Clinical research dashboard

Start the [local API](#local-aggregate-api) above in one PowerShell terminal. From the project root in a second terminal run:

```powershell
$env:MEDISHIELD_API_URL = "http://127.0.0.1:8000"
.\.venv\Scripts\python.exe -m streamlit run dashboard/app.py --server.address 127.0.0.1 --server.port 8501
```

Open [MediShield](http://127.0.0.1:8501). The API URL defaults to the value above. Configure it on the Streamlit server only, without the `/api/v1` suffix. Use a trusted local API. The dashboard requires neither the database path nor a secret key. Stop each process with Ctrl+C.

- **Overview** requests the featured question and three independent cohorts. The bars compare released groups that may overlap. Use Refresh to request a new snapshot of those results.
- **Research Lab** starts with the featured filters. Choose a preset or custom filters, select a generic name or product code, review the summary and select Run Query. Each numeric comparison uses the observation's canonical unit. Timing and age use the first matching medication start. Editing criteria clears the last release. Reset clears the editor.
- **Data Pipeline** displays coarse patient and retained-record ranges along with ingestion and normalization reconciliation checks. Withheld ranges stay withheld.
- **Privacy Center** presents the current policy, linkage design and unresolved risks. Its **Privacy Risk Simulator** grew from the requirement to explain combined-query disclosure. Try 9 and 10, then compare fictional groups of 25 and 24. Both totals can pass while subtraction reveals a group of one. The local exercise uses no clinical queries and cannot certify privacy. See [simulation limits](docs/PRIVACY.md#privacy-risk-simulator).
- **Validation** lets you send three deliberately invalid requests and inspect the API's sanitized rejection.
- **Documentation** covers methods, quality rules, architecture, PowerShell setup and local API links.

The server-side HTTPX client validates response models and uses fixed routes, timeouts and sanitized errors. Suppressed results never enter charts. Keep both servers local. The services lack production identity controls and protection against differencing related queries. Never infer a withheld value by subtracting aggregates.

The Phase 7 suite passed 106 tests. Streamlit AppTest verified all six pages against the live API and the existing snapshot. Browser visual review remains pending.

## Research goal

The official protected snapshot yielded **66 distinct qualifying patients**. Run the mandatory research query locally with the existing virtual environment:

```powershell
.\.venv\Scripts\python.exe -m medishield.research --database .\outputs\phase4.duckdb
```

The command returns only the privacy-released JSON result. Applications can import `ResearchQuery` and `run_query` from `medishield.research`. The independent reference calculation matched the SQL result. The full suite passed 66 tests. See [query semantics, examples and limitations](docs/RESEARCH.md).

Count distinct adults at their first metformin start who have type 2 diabetes recorded at any time and a subsequent HbA1c above 5.7% on a later calendar day. The release threshold is 10 patients.

## Project layout

- `medishield/` contains the CLI, configuration, database management, ingestion, normalization and local vocabularies.
- `tests/` contains synthetic pytest and AppTest checks. `dashboard/` contains the Streamlit entry point, HTTPX client, shared components, research editor, other pages and styles.
- `docs/` contains the source profile and clinical normalization rules.

See [project requirements](AGENTS.md) and the [AI usage log](AI_LOG.md).
