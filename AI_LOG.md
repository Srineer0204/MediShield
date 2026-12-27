# MediShield AI usage log

## 2026-12-27 · Phase 1 · Codex

The project owner supplied the requirements, synthetic CSVs and existing environment. Codex inspected the workspace, read the headers, checked package metadata and Git exclusions, and drafted the project instructions, package layout, dependency pins, README and aggregate analysis.

Codex used temporary Python code with an in-memory DuckDB database. A follow-up count check initially used the unsupported relation method `fetchone()`. Switching to `fetchall()` confirmed all four totals. A separate unit check distinguished literal `null` from blank fields. A first Git check used a wildcard, then Codex checked each actual CSV path explicitly.

Codex checked the documented schemas against the four headers, verified all seven direct dependency pins and ran pip check successfully. The temporary profiling script was removed after analysis.

The report describes the supplied snapshot. Medication mapping, unit conversions and duplicate handling are proposals. No source data was edited, no patient cohort was computed and no application tests were run.
