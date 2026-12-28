"""Research presets, distinct aggregate comparison and interactive editor."""

from dataclasses import asdict
from html import escape

import streamlit as st

from dashboard.client import ApiError, ClinicalAPI, Filters, InvalidQuery
from dashboard.components import FLOOR, QUESTION, navigate, result_card, result_markup, title
from medishield.research import MANDATORY

FEATURED = Filters(**asdict(MANDATORY)).model_dump(exclude_none=True)
DIABETES = {"diagnosis": FEATURED["diagnosis"]}
METFORMIN = {"generic_name": FEATURED["generic_name"]}
HBA1C = {key: FEATURED[key] for key in ("observation", "operator", "threshold", "unit")}
PRESETS = {
    "Featured study": FEATURED,
    "Type 2 diabetes": DIABETES,
    "Metformin": METFORMIN,
    "HbA1c above 5.7%": HBA1C,
    "Custom query": {},
}


def overview(api: ClinicalAPI) -> None:
    title("Overview", "Explore distinct patient groups in the protected clinical dataset.")
    results = {}
    with st.spinner("Checking the featured study and three independent queries…"):
        for name in list(PRESETS)[:4]:
            try:
                results[name] = (api.get("research/featured") if name == "Featured study"
                                 else api.query(PRESETS[name]))
            except ApiError as error:
                st.error(f"{name} · {error}")
    featured = results.get("Featured study")
    with st.container(horizontal=True, gap="xsmall"):
        st.badge("Synthetic Clinical Dataset", color="blue", icon=":material/database:")
        if featured is not None:
            st.badge("Featured result withheld" if featured.suppressed else "Featured count released",
                     color="orange" if featured.suppressed else "green",
                     icon=":material/verified_user:")
    result_card(QUESTION, featured, hero=True)
    with st.container(horizontal=True, vertical_alignment="center"):
        st.button("Open Research Lab", icon=":material/arrow_forward:", icon_position="right",
                  type="primary", on_click=navigate, args=("Research Lab",))
        st.caption("Age 18+ at first start  ·  Diagnosis on any date  ·  Later calendar days only")
    st.subheader("Independent cohorts", anchor=False)
    cards = "".join(result_markup(name, results.get(name)) for name in list(PRESETS)[1:4])
    st.html(f'<div class="ms-grid ms-cohorts">{cards}</div>')

    released = {name: result.count for name, result in results.items()
                if name != "Featured study" and not result.suppressed}
    if released:
        maximum = max(released.values())
        bars = "".join(
            f'<div class="ms-bar">{escape(name)}<span aria-hidden="true">'
            f'<i style="width:{count / maximum:.3%}"></i></span><b>{count:,}</b></div>'
            for name, count in released.items()
        )
        st.html(f'<section class="ms-chart"><h3>Distinct patients by filter</h3>'
                f'Groups may overlap. Each bar uses one filter.{bars}</section>')
    else:
        st.info("No released results are available for comparison.")
    st.caption(FLOOR)


def summarize(q: dict) -> str:
    parts = []
    if "diagnosis" in q:
        parts.append(f"Diagnosis {q['diagnosis']} on any date")
    if "generic_name" in q or "medication_code" in q:
        drug = q.get("generic_name") or f"product {q['medication_code']}"
        age = f"age {q['minimum_age']} or older at " if "minimum_age" in q else ""
        parts.append(f"{age}first start of {drug}")
    if "observation" in q:
        lab = "HbA1c" if q["observation"] == HBA1C["observation"] else q["observation"]
        if "operator" in q:
            boundary = str(q["threshold"]) if q["threshold"] is not None else "…"
            lab += f" {q['operator']} {boundary} {q['unit']}"
        if q.get("after_first_start"):
            lab += " on a later day than first treatment"
        parts.append(f"at least one {lab} observation")
    return " AND ".join(parts) or "Choose at least one clinical filter."


def reset(preset: str = "Custom query") -> None:
    for key in list(st.session_state):
        if key.startswith("filter_") or key == "last_release":
            del st.session_state[key]
    st.session_state.preset = preset
    st.session_state.filter_seed = preset


def change_preset() -> None:
    reset(st.session_state.preset)


def mark_custom() -> None:
    st.session_state.preset = "Custom query"


def editor(options) -> dict:
    preset = st.selectbox("Study preset", list(PRESETS), key="preset", on_change=change_preset)
    # Keep widget defaults stable when an edit changes the displayed label.
    seed = PRESETS[st.session_state.get("filter_seed", preset)]
    filters = {}
    with st.container(border=True, gap="xsmall"):
        st.markdown("**Clinical criteria**")
        left, right = st.columns(2)
        with left:
            diagnosis = st.selectbox(
                "Diagnosis · SNOMED", [None, *options.diagnosis_codes],
                index=[None, *options.diagnosis_codes].index(seed.get("diagnosis")),
                key="filter_diagnosis", on_change=mark_custom,
                format_func=lambda x: "Any diagnosis" if x is None else
                (f"Type 2 diabetes · {x}" if x == DIABETES["diagnosis"] else x),
                help="A matching diagnosis can occur on any date.",
            )
            if diagnosis:
                filters["diagnosis"] = diagnosis
        with right:
            mode = st.radio("Medication filter", ["Generic name", "Product code"],
                            horizontal=True, key="filter_mode", on_change=mark_custom)
            generic = mode == "Generic name"
            choices = options.generic_names if generic else options.medication_codes
            selected = seed.get("generic_name") if generic else None
            medication = st.selectbox(
                mode, [None, *choices], key="filter_drug_" + str(generic), on_change=mark_custom,
                index=choices.index(selected) + 1 if selected in choices else 0,
                format_func=lambda x: x or "No medication filter",
            )
            if medication:
                filters["generic_name" if generic else "medication_code"] = medication
        if medication:
            with left:
                age = st.number_input("Minimum age at first start (years)", min_value=0,
                                      max_value=9999, value=seed.get("minimum_age"),
                                      placeholder="Any age", key="filter_age", on_change=mark_custom)
                if age is not None:
                    filters["minimum_age"] = age

    with st.container(border=True, gap="xsmall"):
        st.markdown("**Laboratory criteria**")
        labs = list(options.observation_units)
        default = seed.get("observation")
        code = st.selectbox(
            "Observation code", [None, *labs], key="filter_lab", on_change=mark_custom,
            index=labs.index(default) + 1 if default in labs else 0,
            format_func=lambda x: "No laboratory filter" if x is None else
            ("HbA1c · " + x if x == HBA1C["observation"] else x),
        )
        if code:
            filters["observation"] = code
            unit = options.observation_units[code]
            left, right = st.columns(2)
            with left:
                ops = [None, *options.operators]
                op = st.selectbox("Comparison", ops, key="filter_op", on_change=mark_custom,
                                  index=ops.index(seed.get("operator")),
                                  format_func=lambda x: x or "Any result")
            with right:
                value = st.number_input(
                    f"Threshold ({unit})", value=seed.get("threshold") if code == default else None,
                    step=0.1, format="%.17g", disabled=not op, key="filter_value_" + code,
                    placeholder="Enter a value", on_change=mark_custom,
                )
            if op:
                filters.update(operator=op, threshold=value, unit=unit)
            if medication:
                filters["after_first_start"] = st.checkbox(
                    "Only observations on a later calendar day than first treatment",
                    value=seed.get("after_first_start", False), key="filter_after", on_change=mark_custom,
                    help="The first matching prescription sets the date. Same-day tests are excluded.",
                )
    return filters


def lab(api: ClinicalAPI) -> None:
    title("Research Lab", "Combine clinical filters to count distinct patients.")
    options = api.get("research/options")
    if (DIABETES["diagnosis"] not in options.diagnosis_codes
            or METFORMIN["generic_name"] not in options.generic_names
            or options.observation_units.get(HBA1C["observation"]) != HBA1C["unit"]
            or HBA1C["operator"] not in options.operators):
        st.warning("Clinical options are unavailable. Refresh after checking the API.")
        return
    filters = editor(options)
    if st.session_state.get("last_release", (None,))[0] != filters:
        st.session_state.pop("last_release", None)
    with st.container(border=True, gap="xsmall"):
        st.markdown("**Query summary**")
        st.write(summarize(filters))
        with st.container(horizontal=True):
            run = st.button("Run Query", type="primary", icon=":material/play_arrow:")
            st.button("Reset", on_click=reset, icon=":material/restart_alt:")
    if run:
        st.session_state.pop("last_release", None)
        if not filters:
            st.warning("Select a diagnosis, medication or observation to run a query.")
        elif "threshold" in filters and filters["threshold"] is None:
            st.warning("Enter a numeric threshold or select Any result.")
        else:
            try:
                with st.spinner("Checking distinct patients and release policy…"):
                    result = api.query(Filters(**filters).model_dump(exclude_unset=True))
                st.session_state.last_release = (filters, result)
            except InvalidQuery:
                st.warning("The API rejected this combination. Check the filters and units.")
    if "last_release" in st.session_state:
        result_card("Research result", st.session_state.last_release[1], hero=True)
    else:
        st.caption(FLOOR)

