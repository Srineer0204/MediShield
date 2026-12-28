"""Operational, privacy, validation and help views."""

from html import escape

import streamlit as st

from dashboard.client import ApiError, ClinicalAPI, InvalidQuery
from dashboard.components import panel_grid, result_card, title
from dashboard.research import DIABETES, HBA1C, QUESTION
from dashboard.simulator import privacy_simulator


def volume_range(band: str | None) -> str:
    if not band:
        return "Withheld"
    lower, _, upper = band.partition("-")
    if lower.isdecimal() and upper.isdecimal():
        return f"{int(lower):,}–{int(upper):,}"
    return "Unavailable"


def diagram(steps: tuple[str, ...]) -> None:
    nodes = "".join(f"<span>{escape(label)}</span>" for label in steps)
    st.html(f'<div class="ms-flow">{nodes}</div>')


def pipeline(api: ClinicalAPI) -> None:
    title("Data Pipeline", "Follow the four source files through to the research API.")
    steps = ("Source CSVs", "Ingestion", "Normalization", "Pseudonymization",
             "Protected database", "Research API")
    diagram(steps)
    summary = api.get("overview")
    stages = api.get("pipeline/summary")
    st.subheader("Protected snapshot", anchor=False)
    st.write("Patient range", volume_range(summary.patient_range))
    st.caption("Clinical domains: " + ", ".join(summary.clinical_domains))
    if not stages:
        st.info("No pipeline summary was returned.")
    for stage in stages:
        with st.container(border=True):
            cols = st.columns(4)
            cols[0].markdown(f"**{stage.dataset.title()}**")
            cols[1].write(volume_range(stage.retained_record_range))
            for column, name, passed in [
                (cols[2], "Ingestion", stage.ingestion_reconciled),
                (cols[3], "Normalization", stage.normalization_reconciled),
            ]:
                column.badge(f"{name} · " + ("Balanced" if passed else "Review"),
                             color="green" if passed else "red")
    st.caption("Ranges describe retained records. A patient can have multiple events. "
               "Balanced means the stage accounts for all incoming records.")
    st.subheader("Clinical quality rules", anchor=False)
    panel_grid([
        ("Exact duplicates", "Keep the earliest identical source record. Separate encounters "
         "remain distinct. Operators can trace each removal by file and record position."),
        ("Calendar dates", "Validate full timestamps and preserve the written day. "
         "Reject impossible dates and stops before starts."),
        ("Medication mapping", "Map reviewed products to ingredients. Preserve unresolved "
         "products by code and keep uncertain generic names empty."),
        ("Canonical units", "Accept reviewed unit equivalents and verified conversions. "
         "Quarantine unsupported results before publication."),
    ])


def privacy(api: ClinicalAPI) -> None:
    title("Privacy Center", "How patient linkage works and what researchers can learn.")
    policy = api.get("privacy/policy")
    with st.container(border=True):
        st.subheader("Release policy", anchor=False)
        for rule in policy.safeguards:
            st.write(":material/verified_user:", rule)
    panel_grid([
        ("Stable patient linkage", "HMAC-SHA256 with an operator-held secret creates "
              "the same pseudonym for one patient across all files and same-key reruns. "
              "The temporary linkage map disappears when processing ends."),
        ("Restricted clinical fields", "Names, addresses and unnecessary free text are "
              "excluded. The clinical engine uses dates internally for treatment timing and age. "
              "Research connections open read-only. The dashboard receives aggregate responses."),
    ])
    st.subheader("Disclosure risks", anchor=False)
    for risk in policy.limitations:
        st.warning(risk)
    privacy_simulator()


CASES = {
    "Incompatible lab unit": ({**HBA1C, "unit": "mg/dL"},
                              "HbA1c requires its canonical percent unit for this code."),
    "Unsupported operator": ({**HBA1C, "operator": "!="},
                             "The comparison must be one of the API's reviewed operators."),
    "Age without medication": ({**DIABETES, "minimum_age": 18},
                               "Age at first start needs a medication to define that date."),
}


def validation(api: ClinicalAPI) -> None:
    title("Validation", "Send intentionally invalid filters to the live research endpoint.")
    choice = st.radio("Invalid input", list(CASES), key="scenario")
    payload, reason = CASES[choice]
    request, response_panel = st.columns(2, border=True)
    with request:
        st.subheader("Request body", anchor=False)
        st.json(payload)
        st.write(reason)
        send = st.button("Send invalid request", type="primary")
    with response_panel:
        st.subheader("API response", anchor=False)
        if send:
            try:
                with st.spinner("Waiting for API validation…"):
                    response = api.query(payload)
            except InvalidQuery as error:
                st.success("Rejected by API · HTTP 422")
                st.json({"error": str(error)})
            else:
                st.warning("The API accepted this input. Review the validation contract.")
                result_card("API response", response)
        else:
            st.caption("Send the request to see the current API response.")


def documentation(api: ClinicalAPI) -> None:
    title("Documentation", "A guide to the local synthetic clinical research workspace.")
    st.write("MediShield helps researchers count distinct patients who meet combined clinical "
             "criteria while keeping source records under operator control.")
    st.subheader("Featured study", anchor=False)
    st.write(QUESTION)
    st.markdown(
        f"- Match type 2 diabetes (SNOMED {DIABETES['diagnosis']}) on any date.\n"
        "- Use the earliest retained metformin start. Require 18 completed years on that "
        "day. For a February 29 birth, use March 1 in non-leap years.\n"
        f"- Require a finite HbA1c (LOINC {HBA1C['observation']}) in percent strictly above "
        "5.7 on a later calendar day. Same-day values cannot qualify.\n"
        "- Count each person once, even with repeated tests or prescriptions."
    )
    st.subheader("Architecture and quality", anchor=False)
    diagram(("Clinical CSVs", "DuckDB processing", "Protected snapshot",
             "FastAPI aggregates", "Streamlit dashboard"))
    st.write("DuckDB stages CSV files in memory, checks dates, removes exact extra copies, "
             "validates patient links and standardizes medications and units. The pipeline "
             "publishes minimized pseudonymous tables. FastAPI runs read-only queries and "
             "applies the release policy. Streamlit calls FastAPI on the server.")
    st.write("Pseudonyms and exact event dates still carry linkage risk. Repeated queries "
             "may reveal small groups. Keep both services on a trusted local machine.")
    with st.expander("Local setup and usage", expanded=True):
        st.write("From the project root, use the prepared environment and protected snapshot. "
                 "Start the API and dashboard in separate PowerShell terminals.")
        st.code(r"""$env:MEDISHIELD_DATABASE = ".\outputs\phase4.duckdb"
.\.venv\Scripts\python.exe -m uvicorn medishield.api:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log --no-proxy-headers""", language="powershell", wrap_lines=True)
        st.code(r""".\.venv\Scripts\python.exe -m streamlit run dashboard/app.py --server.address 127.0.0.1 --server.port 8501""", language="powershell", wrap_lines=True)
        st.write(r"To use an optional date-shifted snapshot, set MEDISHIELD_DATABASE to "
                 r".\outputs\shifted.duckdb before starting the API. Shifting preserves "
                 "intervals and age at medication starts. Calendar dates can change, some "
                 "timelines may stay unchanged, and linkage risk remains.")
        st.write("Choose a study in Research Lab, review its summary and run the query. "
                 "Check Data Pipeline for reconciliation and Privacy Center for release rules.")
        st.markdown("[Swagger UI](http://127.0.0.1:8000/docs) · "
                    "[OpenAPI schema](http://127.0.0.1:8000/openapi.json)")

