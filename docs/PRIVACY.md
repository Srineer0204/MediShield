# Restricted clinical database

MediShield stages, normalizes and pseudonymizes in a single in-memory DuckDB session with disk spilling disabled. This produces a **pseudonymized, still sensitive** database for an operator-controlled aggregate research service. Never give researchers the database file, arbitrary SQL access or operator console output.

## Linkage and key custody

Each normalized patient key is encoded as UTF-8. The message starts with the fixed domain and version `medishield:v1:patient` followed by a NUL byte. Python computes HMAC-SHA256 using a 32-byte key and stores the complete lowercase hexadecimal digest. One transient mapping joins every event to its patient. The key stays outside SQL. Add a distinct domain if a future identifier category genuinely needs linkage. [Python HMAC](https://docs.python.org/3/library/hmac.html)

Use the same protected working directory for repeat runs. An operator can provision a new local key with `--init-key` for a new output path. Exclusive file creation prevents overwriting a concurrent or existing key. The default file is `.secrets/patient-hmac.key`. The application requests restrictive creation modes on POSIX. On Windows, configure a private directory with NTFS permissions for the operator account before provisioning. Git exclusions do not provide access control. [Python secure random generation](https://docs.python.org/3/library/secrets.html)

Alternatively, supply a securely generated 32-byte key encoded as 64 hex characters through the process environment variable `MEDISHIELD_HMAC_KEY`, provisioned by a secret manager. An explicitly configured invalid environment value fails closed even if a valid local file exists. Normal runs never create missing keys. An existing destination also prevents first-run generation. Keep backups of the key separately from source files, databases and logs. Avoid command-line key values, shell history and shared environment dumps.

Key loss prevents reproducing old tokens from the source data. A different key produces a different linkage namespace. Rotate deliberately by rebuilding all four tables into a fresh destination, verifying the snapshot, switching consumers together and retiring old copies under a retention policy. Retained older snapshots remain linkable within their own namespace. Key compromise requires review of access and past disclosures.

## Persisted clinical columns

All four tables retain `patient_token` for internal linkage. Clinical columns are selected explicitly:

| Table | Additional columns | Purpose |
| --- | --- | --- |
| patients | birthdate | Internal exact completed age on the first treatment date, including birthday boundaries. |
| conditions | code, start | Diagnosis classification and calendar date of onset. |
| medications | code, generic_name, start | Product classification, reviewed generic ingredient and treatment chronology. Unresolved names remain null. |
| observations | code, date, numeric_value, units | Lab identity, chronology, validated magnitude and canonical units. Text observations retain their event and a null numeric value. |

By default clinical dates are unchanged. Neither mode rounds numeric measurements. Clinical codes must match the supported numeric code shapes or recognized source observation labels DALY, QALY and QOLS. An unsupported format blocks the entire publication for operator review. Before publication, MediShield also checks mapped ingredient names and numeric observation code/unit pairs against the local normalization rules. Unmapped products may use the reviewed metformin description fallback. Other diagnosis codes, unmapped product codes and text observation codes can come from alternative exports. Operators must verify upstream coding systems and column provenance. A misplaced numeric identifier can look like a valid code and survive these checks, even when its format is correct.

No clinical projection contains a raw ID, source ordinal, encounter or provider key, demographic attribute other than internal birth date, address, name, product description or textual observation result. Date of birth, exact event dates, rare diseases and treatment sequences can support reidentification, particularly when linked with outside data. Stable tokens also enable longitudinal linkage. Never return birth dates or individual tokens to researchers.

## Optional date shifting

With `--shift-dates`, the pipeline computes HMAC-SHA256 with the existing secret over the separate domain `medishield:v1:date-shift`, a NUL byte and the normalized UTF-8 patient identifier. The first eight digest bytes interpreted big-endian select a starting position modulo 730. The next byte’s low bit determines forward or reverse traversal of the circular list from −365 through −1 and +1 through +365 days. Patients can share a displacement. Reproducibility requires the same secret, identifier and retained timeline. New events can invalidate a previous choice.

Equal day shifts can cross birthdays differently in leap years. The pipeline tries candidates until all retained dates stay within years 1–9999 and completed age matches at **every distinct medication start**. It subtracts one from the year difference when the start month/day precedes the birthday. A February 29 birthday advances on March 1 in non-leap years. This covers the earliest start of any supported medication filter. Ages at other events, seasons and cross-patient chronology may change.

The same integer day addition applies to birthdate, condition and medication starts and observation dates. Equal dates stay equal, including same-day labs. Null dates stay null and required missing dates follow normal rejection rules. If every nonzero choice fails, the whole timeline stays unchanged. That fallback retains original dates and provides no temporal protection for that patient.

The non-spilling session holds the mapping in memory. No individual displacement or mapping is logged or published. After transaction validation and detach, a hard link installs the shifted snapshot at a fresh path without replacing an existing file. Keep the directory private. Never distribute paired snapshots. Shared tokens, known events, exact intervals and distinctive patterns can reveal dates or permit linkage. Shifting reduces temporal linkage risk and cannot guarantee anonymity.

## Publication checks

Use a dedicated, trusted destination. A transaction writes the four clinical tables together with ingestion_stats, normalization_stats and rejection_audit. Validation checks patient-token uniqueness, overlap with source patient IDs, join cardinality and exact clinical column names. The complete projected multisets are compared against the transaction's output, preserving repeated events, dates and measurements. Unexpected destination tables, views, incompatible columns, user functions or sequences block publication. Errors roll back the update. Reruns replace all seven tables. Earlier ingestion-only and normalization-only modes require separate report destinations from a protected dataset.

Only operators may inspect counts, processing statistics or detailed audit entries. Source filename plus logical row number can locate an individual source record. The restricted audit is unsuitable for any public chart, diagnostic, download or research endpoint. Database possession grants file-level access. This release does not implement authentication, encryption at rest, secure deletion, OS swap protection or managed backups. Configure host access controls and storage protection separately.

## Privacy Risk Simulator

The project requirement to discuss combined-query disclosure inspired this educational exercise in Privacy Center. Scenario A applies the implemented minimum-count rule to a fictional input. Scenario B assumes a nested group entirely inside a broader one. Both inputs must reach 10. Their difference counts everyone in the broader group outside the nested group. With 25 and 24, the two released totals reveal a group of one. Outside knowledge can make even that group size sensitive.

The simulator runs locally on invented numbers, independently of the page's existing service health and policy requests. It has no patient records, research requests or database connection. The small-gap indicator illustrates the release floor. Equal totals and larger gaps offer no privacy guarantee. The exercise neither identifies people nor measures real disclosure probabilities. History checks, complementary suppression, overlap restrictions and differential privacy are proposed safeguards only.

## Aggregate release

The research engine counts distinct patients and passes that integer to `release_patient_count`. For 0 through 9 it returns exactly `{"suppressed": true, "count": null}`. All counts at least 10 use the same two fields with the released integer and a false flag. Invalid inputs raise a fixed error. Use only this released result for every public representation, including chart labels, tooltips, metadata, caches, errors and exports. Never include underlying event totals or subgroup counts alongside it. The CLI omits all record totals to avoid complementary disclosures. Exact reconciliation statistics stay in operator tables. The API and dashboard share a validator that rejects inconsistent or below-threshold releases before display.

The threshold alone cannot prevent inference. Two allowed overlapping totals can differ by one patient. Repeated filters can isolate rare subgroups, and totals or adjacent chart cells can reveal a suppressed cell by subtraction. Proposed production controls include a restricted query vocabulary, complementary suppression, correlated-query history checks, rate limits, authorization, monitored release review and a budgeted differential privacy mechanism. These additional controls remain future work.
