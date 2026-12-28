# MediShield — Privacy-First Clinical Intelligence

**Dumroo Hackathon 2026 · Problem Statement 3: Mini Clinical Data Platform**

## Project overview

Clinical research requires linking records across files without disclosing individual histories. MediShield reconciles those records locally and answers aggregate questions.

**Coherent Data Set, MITRE, CC BY 4.0.** Four synthetic clinical CSVs supplied for the hackathon.

## Architecture and design decisions

**Four clinical CSVs → ingestion → normalization → pseudonymization and optional date shifting → protected DuckDB snapshot → FastAPI → Streamlit**

One command reads patients, conditions, medications and observations from a configurable directory. DuckDB runs bulk SQL locally without a database server. The pipeline removes exact duplicates, preserves written calendar days, applies reviewed medication mappings and standardizes laboratory units. Blank optional fields become null. Missing essentials trigger rejection.

Restricted audits record each removal by filename, logical record number, stage and safe reason. Atomic publication preserves the previous snapshot if validation fails. HMAC-SHA256 links records consistently without storing an identifier map. FastAPI validates filters and enforces release rules. Streamlit provides interactive controls.

## Research correctness

**66 distinct patients qualified.** Patients had to be at least 18 at their earliest retained metformin start. A type 2 diabetes diagnosis (SNOMED 44054006) could occur on any date. HbA1c (LOINC 4548-4) had to exceed 5.7% on a strictly later calendar day. Repeated events count once per patient. An independent calculation reproduced the result.

## Privacy and safety

The snapshot retains pseudonyms and selected clinical fields. Parameterized, read-only research queries return aggregates. Every count below 10, including zero, produces the same withheld response.

The problem statement’s requirement to explain disclosure from combined queries inspired the interactive Privacy Risk Simulator. Its fictional nested groups of 25 and 24 both meet the release threshold, yet subtraction reveals a group of one. Outside knowledge can make that difference sensitive. These protections are proposed only. Query-history analysis could flag related requests, complementary suppression could withhold another total, and overlap restrictions could block nearly identical filters.

## Verification and original features

MediShield processed **1,891,032 source records**. **134 automated tests passed.** Four synthetic demonstrations confirmed rejection of incompatible units, impossible dates and unknown patient references, plus suppression of a small cohort.

Optional patient-specific date shifting preserves intervals and completed age at every medication start. Both snapshots returned **66**. An independent membership comparison confirmed identical cohorts.

## Limitations and deliberate exclusions

Pseudonymization and shifting cannot guarantee anonymity. This local synthetic-data prototype prioritizes reproducible research within the hackathon timeline. The prototype lacks production authentication, authorization, rate limiting and query-history controls. These require deployment policies beyond the local demo. Clinical vocabulary coverage remains limited to reviewed mappings. Clinical use would require further validation and safeguards.

## Responsible AI usage

ChatGPT supported planning and review. Codex assisted with SQL, safeguards, dashboard code, tests and documentation. DuckDB rejected Codex’s global progress setting, so Codex moved it to the connection. Codex also corrected test assertions when Streamlit exposed badges as Markdown. The owner reviewed desktop screenshots of all six pages and Swagger and manually verified the synthetic demonstration. See the [chronological AI log](../AI_LOG.md).
