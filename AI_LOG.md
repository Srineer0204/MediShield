# MediShield AI usage log

## Phase 8.7 · Final documentation

The owner used ChatGPT for planning and review and Codex for implementation, verification and documentation. The owner supplied the dataset attribution verified against page 2 of the official Problem Statement 3 PDF. Codex used this correction in the README and design, explained the simulator’s origin and proposed disclosure controls, and clarified the optional shifted snapshot in the dashboard. Earlier entries retain the development history, including the rejected DuckDB global setting and the corrected Streamlit badge test.

**Manual verification reported by the owner.** The owner verified desktop screenshots of all six pages and Swagger. The manual synthetic demonstration confirmed UNKNOWN_PATIENT, INVALID_DATE and INCOMPATIBLE_UNIT. The qualifying synthetic query released 10. The stricter query returned `{suppressed:true,count:null}`. This records user verification of behavior and presentation. No independent human source review is claimed.

**Automated verification.** The previous full run passed 134 tests. After the text edit, Codex ran the dashboard and simulator tests with the existing virtual environment, temporary test storage and pytest caching disabled. All 26 passed in 11.81 seconds. Codex cross-checked setup and launch instructions against local entry points. No official dataset was rebuilt for this documentation update.

## Phase 8.6 · Codex

The owner requested a single-page Markdown design for the Dumroo Hackathon submission and confirmed that manual desktop browser verification and the synthetic verification script had passed. Codex used the project documentation, implementation and previous log entries to draft `docs/DESIGN.md`. It checked the cohort rules, dataset description and recorded corrections, including DuckDB progress configuration and Streamlit badge assertions. The design cites prior verification results. This documentation pass did not rerun clinical processing or tests. A4 pagination remains unverified pending PDF conversion.

## Phase 8.5 · Codex

The owner requested final integration and reproducibility checks under feature freeze. Codex added a standalone temporary synthetic CLI demonstration and documented expected and observed outcomes in the README. The command `.\.venv\Scripts\python.exe -B -m scripts.verify_synthetic` verified alternate input, staging, normalization, HMAC linkage and protected publication. The audit contained one UNKNOWN_PATIENT, one INVALID_DATE and one INCOMPATIBLE_UNIT rejection. The synthetic mandatory query released 10 and the stricter query returned a suppressed null.

Both official snapshots were opened read-only. The research engine returned 66 on each. An independent earliest-start calculation with a calendar birthday cutoff compared qualifying sets internally and confirmed identical membership. A temporary original-snapshot Uvicorn service and the shifted demo service each passed all seven live HTTP routes, including featured and custom results and a separate suppressed request. The first background API launch received a Windows file-access denial. Codex restarted the API in the verified read-only context without changing permissions. Streamlit health and the Swagger HTML route responded locally.

Streamlit AppTest used the live shifted API across all six pages. Codex checked release labels, preset edits, stale result clearing, withholding, simulator warnings and nested bounds. A separate run injected a featured-request failure while keeping the independent calls live. Sampled rendered markup had no patient token patterns or restricted field labels. Browser appearance and comprehensive disclosure review remain outside this automated smoke test.

The complete pytest run passed 134 tests in 51.27 seconds with the existing Starlette TestClient warning. Pip check found no dependency conflicts. Installed versions matched the pinned requirements. The Git history scan covered 10 reachable commits and 84 blobs. No recognized dataset headers, database signatures, local secret match, standalone 64-hex values or binary artifacts were flagged. Pattern scans cannot prove the absence of arbitrary secrets. No dependency installation or official rebuild was performed.

## Phase 8.4 · Codex

The owner requested an educational feature based on the requirement to discuss combined-query disclosure. Codex added two fictional exercises to Privacy Center, reused the existing release rule, bounded the nested group and described proposed safeguards separately. It updated the README and privacy guide. The simulator illustrates subtraction risk without estimating real disclosure risk.

Codex added six synthetic cases and extended the existing Privacy Center navigation test. Initial badge assertions failed because Streamlit AppTest represents badges as Markdown. Codex corrected those assertions. The full virtual-environment pytest run with temporary test storage and caching disabled passed **134 tests in 56.98 seconds** with one existing Starlette TestClient deprecation warning. Isolated simulator tests blocked clinical client calls, HTTPX sends and DuckDB connection and execution entry points. Verification used AppTest. Visual browser review remains manual.

## Phase 8.3 · Codex

At the owner's request, Codex added optional domain-separated HMAC date selection, checked calendar ages at every retained prescription start, applied shifts in the temporary clinical projections and added atomic create-only publication for shifted snapshots. Six synthetic cases cover determinism, key changes, calendar boundaries, overflow, fallback, missing-date audit, timeline consistency, disclosure-safe publication and mandatory query semantics.

- `.\.venv\Scripts\python.exe -B -m medishield --input-dir .\data\coherent-clinical-data-csv --database .\outputs\shifted.duckdb --shift-dates` completed in 19.805 seconds using the existing secret. The vocabulary and snapshot checks passed.
- Read-only `run_query` calls returned 66 distinct patients for both official snapshots. Separate SQL using an eighteenth-birthday cutoff and a full outer join found equal qualifying token sets. Equal row counts and multiset comparison after in-memory timeline alignment matched all four clinical tables. Every retained patient moved within bounds. The first comparison script needed PowerShell quoting and DuckDB integer date arithmetic corrections before all checks completed.
- The full virtual-environment pytest suite with a temporary base and cache disabled passed 128 tests in 56.93 seconds with one existing Starlette TestClient deprecation warning.

Fallback can preserve original dates on other inputs. Stable linkage and temporal patterns remain sensitive. The existing official snapshot was read only.

## Phase 8.2 · Codex

The owner requested targeted fixes from the Phase 8.1 audit. Codex removed per-file totals from CLI output while retaining restricted reconciliation and rejection details. The shared API and dashboard model checks suppression flags and counts against the release policy. Publication checks ingredient labels and numeric observation units against existing rules. Numeric identifiers misplaced in clinical fields may still look like legitimate codes.

Codex isolated Overview requests, clarified the release badge and marked edited Research Lab presets as custom while retaining filter values. It corrected the README, API and privacy notes and added synthetic CLI, vocabulary, response and dashboard regressions.

- `.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider --basetemp <unique-temp-directory> -q --tb=short` passed 122 tests in 50.21 seconds, including suppression at 0, 1 and 9 and release at 10 and 11. One existing Starlette TestClient deprecation warning remains.
- `.\.venv\Scripts\python.exe -B -m medishield.research --database .\outputs\phase4.duckdb` returned 66 distinct patients read-only. The existing snapshot was not rebuilt. Publication checks ran on synthetic fixtures. Dashboard verification used AppTest with mocked HTTP responses.

## Phase 7 UI refinement · Codex

After the owner's six-page screenshot review, Codex replaced the inline sidebar SVG with a locally styled shield and gold cross, adjusted shared heading spacing and reduced editor gaps. The threshold uses general numeric formatting with up to 17 significant digits for double precision. The submitted numeric value is unchanged. The pipeline formats existing bands with grouped digits and uses a two-column clinical quality grid. Validation pairs request and response panels. Documentation includes an architecture flow, and Overview identifies the synthetic source and shows the featured API release status.

Codex reviewed overflow and card alignment in the source, added flexible grid tracks, narrow-screen stacking and wrapping for setup commands, and verified formatting for large and withheld ranges. No browser was attached for a visual recheck. The clinical engine, data, API, dependencies and privacy rules were untouched.

- `.\.venv\Scripts\python.exe -m pytest tests/test_dashboard.py -q --tb=short` passed 15 tests in 4.78 seconds.
- `.\.venv\Scripts\python.exe -m pytest -q --tb=short` passed all 106 tests in 42.93 seconds with the existing Starlette TestClient deprecation warning.

## Phase 7 · Codex

The owner approved Phase 6 and requested six Streamlit views. Codex read the project instructions, README, API guide, FastAPI contracts and mandatory research definition. Codex implemented the Streamlit workspace, local theme, server-side HTTPX client, native query controls and released-count comparison, and added synthetic client and AppTest checks. The code imports the existing typed contracts and mandatory preset. All clinical computation remains in the API. No backend files changed, dependencies were added or clinical files regenerated.

Codex used the supplied virtual environment to launch Uvicorn and Streamlit on loopback against outputs/phase4.duckdb. The commands are in [README](README.md). The API health check and Streamlit /_stcore/health returned HTTP 200. AppTest used the live local API on all six pages. Overview rendered the released featured result of **66**, along with 382 for diabetes, 215 for metformin and 1,400 for the lab filter. The editable featured preset also returned 66 through POST. Incompatible units, an unsupported operator and an age filter without medication each produced the live sanitized HTTP 422 response. No clinical records or secrets were displayed.

The first focused suite revealed a mismatch between a preset containing an unused null product code and the submitted JSON. A second comparison identified an automatically added false timing option. Codex aligned preset and submission serialization with explicitly supplied fields, guarded incomplete threshold summaries, and cleared stale releases on filter changes, navigation and errors. An added synthetic test exercised product code selection, canonical unit changes and required numeric input.

- `.\.venv\Scripts\python.exe -m pytest tests/test_dashboard.py -q --tb=short` passed 15 dashboard tests in 4.91 seconds.
- `.\.venv\Scripts\python.exe -m pytest -q --tb=short` passed 106 tests in 42.89 seconds, including all 91 prior tests. The existing Starlette TestClient HTTPX deprecation warning remained.

The computer-use session offered no attached browser. Server health checks and Streamlit element and interaction tests verified functionality. Visual inspection at desktop and mobile widths, physical keyboard navigation and screen-reader behavior remain for manual review. This phase leaves production authentication, query history controls and date shifting outside the implementation.

## Phase 6 · Codex

The owner approved Phase 5 and requested the FastAPI boundary. Codex reviewed project guidance, clinical rules, the research contract and the release policy. Codex added the application factory, strict typed payloads, sanitized error handling, static vocabulary options, protected snapshot summaries, API tests and documentation. The only research engine refactor extracted the existing connection and schema checks for shared read-only use. The API reuses run_query for both research routes. No dependencies, pipeline rebuilds or external clinical services were needed.

Codex chose broad volume ranges and accounting checks to avoid publishing complementary totals. Synthetic checks rejected a numeric diagnosis, an injected comparison operator and a client-selected database path with the same fixed HTTP 422 body. Missing snapshots returned 503 and a simulated internal failure returned a generic 500 without logging the exception. No clinical correctness correction was needed after the first API run.

- `.\.venv\Scripts\python.exe -m pytest tests/test_api.py -q --tb=short -x` passed 25 tests in 10.58 seconds.
- `.\.venv\Scripts\python.exe -m pytest -q --tb=short` passed all 91 tests in 39.92 seconds. Starlette warned about future changes to the HTTPX TestClient backend. Codex retained the installed dependencies.
- A local Python smoke harness started a Uvicorn Server on 127.0.0.1:8000 with access logging disabled, used HTTPX with environment proxies disabled, and shut down the server. All seven routes, /docs and /openapi.json returned HTTP 200. The restricted outputs/phase4.duckdb snapshot released 66 for the featured question, 382 for diagnosis, 215 for metformin and 1,400 for the lab comparison. The equivalent PowerShell launch command is in README.md.

The operator configures the file. The local service still lacks authentication, authorization, rate limiting and correlated-query defenses. No dashboard or date shifting was implemented.

## Phase 5 · Codex

The owner approved Phase 4 and requested aggregate research queries. Codex reviewed the project instructions, prior documentation and existing clinical and privacy contracts. Codex implemented the typed filter model, parameterized aggregate query, protected-schema checks, read-only research CLI, synthetic reference tests and research documentation. The existing publication and key-management workflows were preserved.

The released mandatory count was **66 patients**. A separately implemented Python calculation on the official protected snapshot agreed. It used minimum start dates, birthday date replacement and set membership. Synthetic tests isolated individual eligibility changes using ten eligible background patients. No exact suppressed totals or patient data were printed. Diagnosis-only, medication-only and laboratory-only calls released 382, 215 and 1,400 patients respectively.

- `.\.venv\Scripts\python.exe -m medishield.research --database outputs/phase4.duckdb` returned the released JSON object. A timed final engine call took 0.1951 seconds including setup and validation.
- Codex added database function/sequence checks and explicitly disabled progress output during review. The initial suite passed 64 tests. Two more cases checked an actual leap-day treatment and a qualifying lab between prescriptions. The final `.\.venv\Scripts\python.exe -m pytest -q --tb=short` passed **66 tests in 28.94 seconds**, including the original 30.

The verified Phase 4 snapshot already existed, so the pipeline did not need rebuilding. No external services, public API or dashboard were introduced. Threshold suppression alone cannot prevent differencing across overlapping releases.

## 2026-12-27 · Phase 4 · Codex

The owner approved Phase 3 and requested a restricted pseudonymized database and an aggregate-count release policy. Codex reviewed the five project documents and existing implementation, checked the Python standard library documentation, and implemented local key provisioning, domain-separated HMAC-SHA256, explicit clinical projections, transactional validation, suppression and synthetic tests. No dependency or external service was added. The secret and clinical data stayed local.

An aggregate format check confirmed that all official condition, medication and observation codes fit the supported shapes. Codex added a publication guard against unexpected destination objects and incompatible existing columns, so an existing operator database cannot silently carry extra tables into a protected snapshot. Additional tests checked a computed token colliding with a rejected source identifier and a free-text value in a code field.

- `.\.venv\Scripts\python.exe -m medishield --input-dir data/coherent-clinical-data-csv --database outputs/phase4.duckdb --init-key` completed in **17.325 seconds**. The repeat command without the initialization flag completed in **14.974 seconds**. Both produced the Phase 3 retained counts.
- A separate read-only inspection verified all seven table names, clinical column lists, patient-token uniqueness and format, event linkage, and per-table counts against normalization statistics. No identifiers, clinical rows or key values were printed. The transaction compared the projected clinical values including dates and measurements with the published multisets.
- `.\.venv\Scripts\python.exe -m pytest -q --tb=short` passed **30 tests in 12.46 seconds**, including the 16 prior cases. Boundary inputs 0, 1 and 9 returned the same suppressed payload. Inputs 10 and 11 were released. Same-key reruns, different-key linkage, invalid configuration and failed publication were exercised with synthetic data. `git check-ignore -v` verified exclusions for the key path and generated database.

The database and row-reference audit require operator access controls. Exact dates and repeated releases retain disclosure risk. The local policy is ready for integration into Phase 5. No public query service, final research cohort, dashboard or date shifting was implemented.

## 2026-12-27 · Phase 3 · Codex

The owner approved ingestion and requested normalization in the existing session. Codex read the four project documents and existing ingestion code, inspected aggregate product frequencies, code/description pairs and observation unit distributions, and reviewed DailyMed and LOINC references linked in [the rule document](docs/NORMALIZATION.md). Codex drafted the local ingredient and unit dictionaries, SQL validation, projections, reconciled statistics, combined command, tests and documentation. No dependencies were added.

The CLI now explicitly requests normalization. The Phase 2 library default still stages alone. A first combined run took 13.679 seconds. Follow-up aggregate checks in memory found one extra HbA1c copy and no metformin loss. Comparing product ingredient tokens against source descriptions left 16 brand-only codes unresolved. The code preserves these for review. Plain mL/min lacked the required indexed unit for the GFR code, so these records were quarantined. No body-surface conversion was inferred.

Codex revised the CLI to show both stages, expanded the change counters and checked empty inputs. A DuckDB probe showed countif on an empty relation returned NULL. Switching to filtered counts and adding a header-only fixture verified explicit zeroes. Codex also tightened the full metformin spelling match, handled numeric missing markers separately and restricted categorical units.

- The original 11 pytest cases passed. The combined suite first passed 15 cases, then `.\.venv\Scripts\python.exe -m pytest -q --tb=short` passed **16 tests in 5.02 seconds** including the empty-input case. Synthetic examples included conflicting keys, invalid calendar dates, reversed stops, nonfinite numbers and incompatible units.
- `.\.venv\Scripts\python.exe -m medishield --input-dir data/coherent-clinical-data-csv --database outputs/phase3.duckdb` completed in **12.393 seconds**. All 1,891,032 rows staged. Normalization retained 1,875,073 and audited 15,959. The detailed results and primary reasons are in the rule document. A read-only query confirmed the three operational tables and rejection counts. Git excluded the report.

Limitations include local terminology coverage, unresolved brands, conservative unit quarantine and memory-only clinical outputs. No cohort, API, dashboard or pseudonymization was implemented. Only aggregate clinical frequency checks were used for verification.

## 2026-12-27 · Phase 1 · Codex

The project owner supplied the requirements, synthetic CSVs and existing environment. Codex inspected the workspace, read the headers, checked package metadata and Git exclusions, and drafted the project instructions, package layout, dependency pins, README and aggregate analysis.

Codex used temporary Python code with an in-memory DuckDB database. A follow-up count check initially used the unsupported relation method `fetchone()`. Switching to `fetchall()` confirmed all four totals. A separate unit check distinguished literal `null` from blank fields. A first Git check used a wildcard, then Codex checked each actual CSV path explicitly.

Codex checked the documented schemas against the four headers, verified all seven direct dependency pins and ran pip check successfully. The temporary profiling script was removed after analysis.

The report describes the supplied snapshot. Medication mapping, unit conversions and duplicate handling are proposals. No source data was edited, no patient cohort was computed and no application tests were run.

## 2026-12-27 · Phase 2 · Codex

The owner approved Phase 1 and supplied the ingestion requirements and future normalization decisions. Codex read the project instructions, README, log and dataset profile before editing. Codex implemented configuration, DuckDB session and report management, validation, ingestion, the CLI, synthetic pytest fixtures and documentation. The supplied environment and dependencies were reused.

Synthetic parser experiments showed that collecting DuckDB rejects alone could miss an unterminated quote or a blank record and produce multiple errors for one surplus-field record. Codex added independent strict CSV structure checks, compared logical positions, deduplicated parser errors per record and restored original positions for accepted records. Raw diagnostic tables stay in memory. The check adds another pass over the source and requires stable files. All staging must fit in memory.

The first official command failed at database initialization because DuckDB rejected a global progress-bar setting. Codex moved that setting to the connection and corrected the failure message. The first pytest run had eight passes and one failure. A synthetic rerun fixture mixed CRLF and LF. Codex reproduced the strict parser failure, used consistent line endings in the fixture and reran the tests. Nine passed. After separating parsing from staging, Codex added blank-record and publication rollback tests.

- `.\.venv\Scripts\python.exe -m pytest -q --tb=short` finished with **11 passed in 2.79 seconds**.
- `.\.venv\Scripts\python.exe -m medishield --input-dir data/coherent-clinical-data-csv` completed twice in 8.675 and 8.277 seconds. Both runs staged 3,539 patients, 35,874 conditions, 371,210 medications and 1,480,409 observations with zero CSV rejects. The [README](README.md) records the second run's per-file durations.
- A read-only DuckDB check through the virtual environment confirmed four report rows matching Phase 1, 1,891,032 staged records, zero audit entries and only the two report tables. `git check-ignore -v` confirmed the input files, interpreter and report are excluded. `git status --short --ignored` confirmed generated outputs were ignored. `python -m pip check` in the virtual environment found no broken requirements.

The output is the latest completed operational report. Clinical validation, pseudonymization and research results remain pending. The owner directed Phase 3 to reject reversed medication intervals, superseding the Phase 1 handling proposal.
