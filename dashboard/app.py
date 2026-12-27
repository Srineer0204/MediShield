"""Streamlit entry point. All clinical requests go to the local FastAPI service."""

import streamlit as st

from dashboard.client import ApiError, ClinicalAPI
from dashboard.components import sidebar
from dashboard.pages import documentation, pipeline, privacy, validation
from dashboard.research import lab, overview

st.set_page_config(page_title="MediShield | Clinical Intelligence", page_icon="🛡️", layout="wide")

PAGES = {
    "Overview": overview,
    "Research Lab": lab,
    "Data Pipeline": pipeline,
    "Privacy Center": privacy,
    "Validation": validation,
    "Documentation": documentation,
}

api = ClinicalAPI()
page = sidebar(api)
try:
    with st.spinner(f"Loading {page}…"):
        PAGES[page](api)
except ApiError as error:
    st.session_state.pop("last_release", None)
    st.error(str(error))
st.button("Refresh", icon=":material/refresh:", on_click=st.session_state.pop,
          args=("last_release", None))

