# MediShield

**Privacy-First Clinical Intelligence**  
Built for Dumroo Hackathon 2026 · Problem 3 · Mini Clinical Data Platform

MediShield turns four synthetic CSVs into a local, pseudonymized database for aggregate research. **66 distinct patients** qualified on the supplied dataset. They had type 2 diabetes recorded at any time, were at least 18 at their earliest retained metformin start and had an HbA1c strictly above 5.7% on a later calendar day. Independent verification confirmed identical membership before and after date shifting.

[Design document](docs/DESIGN.md) · [Research rules](docs/RESEARCH.md) · [AI usage log](AI_LOG.md)

## Architecture

Python checks CSV structure and reconciles source records. DuckDB stages and normalizes in memory. HMAC-SHA256 links records before transactional publication. FastAPI validates aggregate queries against the read-only snapshot. Streamlit uses HTTPX to request released results from FastAPI. Pytest covers the pipeline, API and dashboard.

## Local setup

From the project root on Windows 11, install Python 3.14 and its Windows launcher. After cloning, create the virtual environment once with `py -3.14 -m venv .venv`.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

## Dataset and directory layout

**Coherent Data Set, MITRE, CC BY 4.0.** Four synthetic clinical CSVs supplied for the hackathon. See the [data profile](docs/DATA_ANALYSIS.md) and [normalization rules](docs/NORMALIZATION.md).

Obtain the supplied CSVs separately and place them under the project root as shown. The pipeline creates the key and output directories. Keep these local files out of Git.

```text
data/coherent-clinical-data-csv/
    patients.csv
    conditions.csv
    medications.csv
    observations.csv
```

The command validates all headers before staging. Supply UTF-8, comma-delimited files with a header, consistent line endings and double quotes for fields containing commas or newlines. A UTF-8 BOM is accepted. Header order and case can vary.

| Filename | Minimum required columns |
| --- | --- |
| patients.csv | Id, BIRTHDATE |
| conditions.csv | PATIENT, START, CODE |
| medications.csv | PATIENT, START, CODE, DESCRIPTION |
| observations.csv | PATIENT, DATE, CODE, VALUE, UNITS |

Additional columns stay in memory. Header names must be unique ignoring case, begin with a letter or underscore and contain only ASCII letters, digits and underscores. MediShield reserves `source_file`, `record_number` and `ordinality`. The [field rules](docs/NORMALIZATION.md) distinguish required row values from optional fields.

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

The official run processed 1,891,032 source records, retained 1,875,073 and audited 15,959 removals. Exact reconciliation statistics and rejection details are restricted to operators.

## Research query

Run the mandatory research query locally with the existing virtual environment:

```powershell
.\.venv\Scripts\python.exe -m medishield.research --database .\outputs\phase4.duckdb
```

## Local aggregate API

Start the FastAPI server from the project root with the existing protected snapshot:

```powershell
$env:MEDISHIELD_DATABASE = ".\outputs\phase4.duckdb"
.\.venv\Scripts\python.exe -m uvicorn medishield.api:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log --no-proxy-headers
```

Open [Swagger UI](http://127.0.0.1:8000/docs) and [OpenAPI JSON](http://127.0.0.1:8000/openapi.json). See the [seven endpoints, filter examples and deployment limits](docs/API.md).

To demonstrate date shifting, set `$env:MEDISHIELD_DATABASE = ".\outputs\shifted.duckdb"` in the API terminal before startup. Restart FastAPI after changing snapshots.

## Clinical research dashboard

Start the [local API](#local-aggregate-api) above in one PowerShell terminal. From the project root in a second terminal run:

```powershell
$env:MEDISHIELD_API_URL = "http://127.0.0.1:8000"
.\.venv\Scripts\python.exe -m streamlit run dashboard/app.py --server.address 127.0.0.1 --server.port 8501
```

Open [MediShield](http://127.0.0.1:8501). The API URL defaults to the value above. Configure it on the Streamlit server only, without the `/api/v1` suffix. Use a trusted local API. The dashboard requires neither the database path nor a secret key. Stop each process with Ctrl+C.

## Privacy Risk Simulator

In Privacy Center, try fictional counts of 9 and 10, then compare nested groups of 25 and 24. The problem statement’s combined-query requirement inspired this exercise. The simulator runs locally without clinical requests. The [privacy guide](docs/PRIVACY.md) explains why subtraction can reveal small groups.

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

## Automated tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q --tb=short
```

The last full run passed **134 tests**. Automated integration checks exercised seven API routes and six Streamlit pages. The owner also verified desktop screenshots and the synthetic demonstration manually.

## Local use and privacy limits

Keep both services bound to loopback on a trusted computer. Keep snapshots and audit tables private. The API withholds every patient count below 10, including zero. Repeated overlapping queries can still disclose sensitive differences. Pseudonyms and shifted dates can support linkage. The prototype lacks production authentication, authorization, rate limits and query-history controls. Vocabulary coverage is limited. Use synthetic data only. See [privacy protections and limitations](docs/PRIVACY.md).
