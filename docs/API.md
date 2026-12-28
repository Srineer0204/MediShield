# MediShield local REST API

Start from the project root in PowerShell, with the existing virtual environment and the operator's protected Phase 4 snapshot.

```powershell
$env:MEDISHIELD_DATABASE = ".\outputs\phase4.duckdb"
.\.venv\Scripts\python.exe -m uvicorn medishield.api:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log --no-proxy-headers
```

Open [Swagger UI](http://127.0.0.1:8000/docs) or the [OpenAPI schema](http://127.0.0.1:8000/openapi.json). The factory reads the environment at startup and defaults to `outputs/phase4.duckdb`. A trusted Python caller can pass a Path to `create_app`. The service needs no HMAC key. Use an operator-approved snapshot and keep the server on loopback. Stop with Ctrl+C.

## Routes

| Method and path | Successful response |
| --- | --- |
| GET /api/v1/health | Application and protected schema availability. Failure to open or validate the snapshot returns 503. |
| GET /api/v1/overview | Patient volume band and the fixed clinical domains. |
| GET /api/v1/pipeline/summary | Per-domain ingestion and normalization reconciliation flags and retained record bands. |
| GET /api/v1/research/featured | Released mandatory research result. |
| POST /api/v1/research/query | Released distinct patient count after combining JSON filters with AND. |
| GET /api/v1/research/options | Static diagnosis suggestion, reviewed product codes, generic names, numeric observation codes with canonical units, and operators. |
| GET /api/v1/privacy/policy | Safeguards and remaining limitations. |

Use only the JSON body for filters. No endpoint accepts query parameters. The options are suggestions independent of the snapshot. The [engine contract](RESEARCH.md) covers other syntactically valid codes, age at first treatment, timing and allowed combinations. Use a code or a generic name for medication. Comparisons require an observation, canonical unit, operator and finite threshold. Use strings for codes, integers for age and booleans for temporal flags.

```powershell
$base = "http://127.0.0.1:8000/api/v1"
Invoke-RestMethod "$base/research/featured"
$body = @{observation="4548-4"; unit="%"; operator=">"; threshold=5.7} | ConvertTo-Json
Invoke-RestMethod "$base/research/query" -Method Post -ContentType "application/json" -Body $body
```

Success returns HTTP 200. The official featured response was `{"suppressed":false,"count":66}`. Counts from zero to nine always return `{"suppressed":true,"count":null}`. The API and dashboard share a strict response model. It rejects inconsistent flags, extra fields and released counts below the policy minimum. Never substitute zero or derive an estimate from other responses.

Errors contain only an `error` string. Invalid JSON, unsupported fields, injection strings and incompatible filters return 422. Unknown routes return 404 and unsupported methods return 405. An unavailable or incompatible snapshot returns 503. Unexpected failures return 500. Operators should check configuration and file access locally. No database path, exception or input value is included in the application error body.

## Privacy boundary

Synchronous route functions use worker threads for blocking work. The engine checks the protected schema, binds values, permits reviewed operators and applies the shared release policy before returning any research count. Connections are read-only with external access and disk spilling disabled. Clinical rows and rejection audits are outside the HTTP contract. The server sends no unrestricted CORS headers. The documented command disables access logging. Keep filters out of URLs and avoid body logging in any surrounding software.

Overview and pipeline volumes are powers-of-ten ranges, with null for all volumes below the existing release floor. Retained volumes count records and may include many events for one person. Reconciliation flags check accounting identities. The API omits exact denominators, complementary stage totals, reasons, subgroup frequencies, durations and audit details. These summaries are designed for monitoring dataset scale and pipeline integrity.

This local development server lacks production authentication, authorization, rate limiting, query history checks and stronger disclosure controls. Suppression alone leaves subtraction attacks possible across repeated, overlapping queries. Restrict access to the host and snapshot. Streamlit calls these routes server-side and renders only validated aggregate responses. See [privacy policy and risks](PRIVACY.md).
