# MediShield project instructions

MediShield is a reusable, privacy-first clinical research platform built for Dumroo Hackathon 2026, Problem 3, Mini Clinical Data Platform. Turn raw synthetic clinical CSVs into a clean, privacy-protected dataset for researchers. Prioritize mandatory requirements, correctness, privacy and testing over optional features and polish. Respect each phase's scope.

## Data pipeline and privacy

- Ingest patients.csv, conditions.csv, medications.csv and observations.csv into one DuckDB store. Accept a configurable input directory. Preserve original files. Never hardcode patient IDs, machine-specific paths or research answers.
- Normalize dates, generic medication names and laboratory units. Handle duplicate records, missing fields, invalid dates and unknown patient references explicitly. Document each rule and the actual number of affected rows.
- Account for every input record. Log every rejection or removal, including duplicates, with a privacy-safe source row reference and reason. Never silently discard rows. Keep audit records free of raw identifiers, values and personal details.
- Replace necessary linkage identifiers with stable pseudonyms. Exclude unnecessary personal information. Never expose identifying details through logs, exceptions, API responses, dashboard views or other outputs. Never print patient records or identifiers.
- Provide an aggregate query API with diagnosis, medication and lab value filters. Refuse every patient count below 10, including zero, across all output paths. Explain how differencing repeated or overlapping queries may isolate individuals and document production mitigations such as query history checks and complementary suppression.
- Provide one-command pipeline execution, setup instructions, automated tests and demonstrations of at least three intentionally invalid inputs with their actual handling. Maintain AI_LOG.md throughout development with actual AI contributions, corrections and limitations. Never fabricate dataset statistics, test results or privacy claims.

## Required research question

How many patients aged 18 or over when they started metformin, with type 2 diabetes, had at least one HbA1c above 5.7% after their first metformin date?

- Require type 2 diabetes SNOMED `44054006` on any date. Find the earliest START of **any** metformin row for each patient before applying age or lab filters.
- Use calendar dates as written, with no timezone shift. Compute completed years at first start, accounting for whether the birthday has occurred. Include age 18 and up.
- Require at least one HbA1c LOINC `4548-4` result in `%` strictly greater than 5.7 on a strictly later calendar day. Same-day tests never qualify. Count distinct patients and enforce the release threshold.

## Engineering

- Use Windows PowerShell and the existing `.venv\Scripts\python.exe` for Python commands, package management and tests. Prefer installed DuckDB, Pandas, FastAPI, Uvicorn, Streamlit, Pytest and HTTPX. Avoid unnecessary dependencies, external APIs and paid services.
- Follow PEP 8 and use type hints, reusable testable functions, parameterized queries, input validation and appropriate exception handling. Keep the design simple, modular, maintainable and explainable. Separate ingestion, normalization, privacy, database, query, API and dashboard responsibilities.
- Never commit datasets, generated databases, secrets or identifying information. Check Git status and ignore rules before committing.

## Future user interface

Build a professional clinical research platform in Streamlit with restrained custom styling and stable components. Avoid fragile CSS overrides. Use independent MediShield branding inspired by Dumroo.ai's blue, white and golden-yellow identity. Show “Privacy-First Clinical Intelligence” and “Built for Dumroo Hackathon 2026”. Avoid implying official affiliation or endorsement.

Use primary blue `#1748DA`, accent gold `#F5C542`, light background `#F4F7FC`, dark navy text `#142344`, white and consistent semantic success and error colors. Plan Overview, Data Pipeline, Research Lab, Privacy Center, Validation and Documentation pages. Provide responsive layouts, accessible contrast, meaningful visualizations, loading and empty states, and clear privacy-safe error messages.
