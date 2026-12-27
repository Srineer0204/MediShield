# MediShield

**Privacy-First Clinical Intelligence**  
Built for Dumroo Hackathon 2026 · Problem 3 · Mini Clinical Data Platform

MediShield aims to let researchers query aggregate clinical data while protecting patient identities. Phase 1 provides a project skeleton and a [profile of the official synthetic data](docs/DATA_ANALYSIS.md). Pipeline execution, API queries, privacy enforcement and the Streamlit dashboard are planned for later phases.

## Local setup

From the project root on Windows 11, use Python 3.14 and the existing virtual environment. If starting from a fresh checkout, create the environment once with `py -3.14 -m venv .venv`.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

Place the four original files together in a local directory. The supplied layout uses `data/coherent-clinical-data-csv/` with `patients.csv`, `conditions.csv`, `medications.csv` and `observations.csv`. Keep data, databases and secrets out of Git. The future pipeline will accept a configurable directory.

## Research goal

Count distinct adults at their first metformin start who have type 2 diabetes recorded at any time and a subsequent HbA1c above 5.7% on a later calendar day. The release threshold is 10 patients.

## Project layout

- `medishield/` holds the Python package. Add separate ingestion, normalization, database, privacy, query and API modules as each phase begins.
- `dashboard/` reserves the Streamlit interface and `tests/` reserves automated checks.
- `docs/` contains dataset findings and future rule documentation.

See [project requirements](AGENTS.md) and the [AI usage log](AI_LOG.md).
