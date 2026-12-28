"""Local illustrations using only fictional counts and the shared release rule."""

import streamlit as st

from medishield.privacy import release_patient_count


def difference(broad: int, nested: int) -> int:
    """Compare only fictional groups that could both be released."""
    if (release_patient_count(broad)["suppressed"]
            or release_patient_count(nested)["suppressed"] or nested > broad):
        raise ValueError("Expected two releasable nested groups.")
    return broad - nested


@st.fragment
def privacy_simulator() -> None:
    st.subheader("Privacy Risk Simulator", anchor=False)
    st.caption("Educational simulation · Fictional numbers only. No clinical queries are run.")
    small, overlap = st.columns(2, border=True)
    with small:
        st.markdown("**A · Small cohort suppression**")
        count = st.number_input("Fictional cohort size", 0, 1000, 9, step=1)
        result = release_patient_count(count)
        if result["suppressed"]:
            st.badge("Suppressed", color="orange")
            st.write("The researcher sees no count. Zero and nine look identical.")
        else:
            st.badge(f"Released · {result['count']:,}", color="green")
            st.write("The count meets the minimum for a single result.")
        st.caption("Implemented today · MediShield withholds every count below 10.")
    with overlap:
        st.markdown("**B · Overlapping queries**")
        st.caption("Everyone in the smaller group also belongs to the broader group.")
        left, right = st.columns(2)
        broad = left.number_input("Broader group", 10, 1000, 25, step=1)
        key = "fictional_nested"
        st.session_state[key] = min(st.session_state.get(key, 24), broad)
        nested = right.number_input("Nested group", 10, broad, step=1, key=key)
        gap = difference(broad, nested)
        st.markdown(f"**{broad:,} − {nested:,} = {gap:,}** · Both totals qualify for release.")
        if gap == 0:
            st.badge("Equal groups", color="blue")
            st.write("Nobody is left out in this example. Other comparisons can still reveal details.")
        elif release_patient_count(gap)["suppressed"]:
            st.badge("Small group revealed", color="orange")
            st.write("Subtraction reveals the size of a group too small to release directly. "
                     "Someone who knows the group could infer sensitive information.")
        else:
            st.badge("Larger difference", color="blue")
            st.write("A larger gap cannot guarantee privacy. Other overlapping totals may "
                     "still reveal smaller groups.")
    with st.expander("Possible future protections · Not implemented"):
        st.markdown(
            "- **Query-history analysis** checks what earlier answers already reveal.\n"
            "- **Complementary suppression** withholds an additional total to prevent subtraction.\n"
            "- **Overlap restrictions** limit queries whose groups differ too little.\n"
            "- **Differential privacy** adds calibrated randomness and limits cumulative disclosure."
        )
