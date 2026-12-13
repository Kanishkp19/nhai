"""Findings table with filters and officer decisions."""
import streamlit as st

from ui_common import badge, banner, get_store

st.title("Findings")
banner()
store = get_store()
fs = store.findings()
if not fs:
    st.info("Run the pipeline first.")
    st.stop()
c1, c2, c3 = st.columns(3)
sev = c1.multiselect("Severity", ["Critical", "Major", "Minor", "Advisory"], default=["Critical", "Major", "Minor", "Advisory"])
cat = c2.multiselect("Category", sorted({f.category.value for f in fs}))
stat = c3.multiselect("Status", ["open", "accepted", "dismissed"], default=["open", "accepted", "dismissed"])
view = [f for f in fs if f.severity.value in sev and (not cat or f.category.value in cat) and f.status in stat]
st.caption(f"{len(view)} of {len(fs)} findings")
for f in view:
    with st.expander(f"{f.severity.value} | {f.check_id} | {f.title}"):
        st.markdown(badge(f.severity.value) + f" **{f.category.value}** - {f.status}", unsafe_allow_html=True)
        st.write(f.description)
        st.write("**Suggested action:**", f.suggested_action)
        for e in f.evidence:
            loc = f"{e.doc_name} p{e.page_no}" + (f" {e.sheet.strip()}!{e.cell_ref}" if e.sheet else "")
            st.markdown(f"> {e.quote}\n\n*{loc}{'' if e.quote_verified else ' (unverified)'}*")
        note = st.text_input("Officer note", f.officer_note or "", key=f"n{f.finding_id}")
        a, d = st.columns(2)
        if a.button("Accept", key=f"a{f.finding_id}"):
            store.set_finding_status(f.finding_id, "accepted", note)
            st.rerun()
        if d.button("Dismiss", key=f"d{f.finding_id}"):
            store.set_finding_status(f.finding_id, "dismissed", note)
            st.rerun()
