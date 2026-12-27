"""Shared, locally styled display components for aggregate research."""

from html import escape
from pathlib import Path

import streamlit as st

from dashboard.client import ApiError, ClinicalAPI
from medishield.api import ReleasedCount

QUESTION = (
    "How many adults with type 2 diabetes had an HbA1c above 5.7% "
    "after starting metformin?"
)
FLOOR = "Counts below 10 distinct patients are withheld, including zero."
SUPPRESSED = f"Result suppressed. {FLOOR}"
TITLES = {
    "Overview": "space_dashboard", "Research Lab": "science",
    "Data Pipeline": "account_tree", "Privacy Center": "shield",
    "Validation": "fact_check", "Documentation": "menu_book",
}


def navigate(page: str) -> None:
    st.session_state.pop("last_release", None)
    st.session_state.page = page


def sidebar(api: ClinicalAPI) -> str:
    st.html(Path(__file__).with_name("style.css").read_text(encoding="utf-8"))
    page = st.session_state.setdefault("page", "Overview")
    with st.sidebar:
        st.html("""
        <div class="ms-brand">
          <span class="ms-shield" aria-hidden="true"></span>
          <strong>MediShield</strong>
        </div><div class="ms-sub">Privacy-First Clinical Intelligence</div>
        """)
        st.divider()
        with st.container(key="navigation"):
            for label, icon in TITLES.items():
                st.button(label, key=f"nav_{icon}", width="stretch",
                          icon=f":material/{icon}:", on_click=navigate,
                          args=(label,), type="primary" if page == label else "secondary")
        st.divider()
        try:
            health = api.get("health")
            if health.application != "ok" or health.database != "available":
                raise ApiError("Unavailable")
            st.badge("API connected", color="green", icon=":material/check_circle:")
        except ApiError:
            st.session_state.pop("last_release", None)
            st.badge("API unavailable", color="red", icon=":material/cloud_off:")
        st.caption("Built for Dumroo Hackathon 2026")
    return page


def title(label: str, description: str) -> None:
    st.html(f'<header class="ms-title"><h1>{escape(label)}</h1>'
            f'<p>{escape(description)}</p></header>')


def result_markup(label: str, result: ReleasedCount | None, *, hero: bool = False) -> str:
    if result is None:
        value = "Unavailable"
    elif result.suppressed:
        value = SUPPRESSED
    else:
        value = f'<strong>{result.count:,}</strong> distinct patients'
    style = "ms-feature" if hero else "ms-card"
    return (f'<section class="{style}"><h3>{escape(label)}</h3>'
            f'<div aria-live="polite">{value}</div></section>')


def result_card(label: str, result: ReleasedCount | None, *, hero: bool = False) -> None:
    st.html(result_markup(label, result, hero=hero))


def panel_grid(items: list[tuple[str, str]]) -> None:
    cards = "".join(f'<section class="ms-card"><h3>{escape(name)}</h3>'
                    f'<p>{escape(text)}</p></section>' for name, text in items)
    st.html(f'<div class="ms-grid">{cards}</div>')

