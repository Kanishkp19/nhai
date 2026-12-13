"""Learned requirements: review, approve, reject, edit."""
import streamlit as st

from ui_common import banner, get_store

from dpr.rules.rule_store import approve, dedupe, edit_value, reject

st.title("Learned rules")
banner()
store = get_store()
reqs = store.requirements()
if not reqs:
    st.info("No learned requirements yet. Run the pipeline with LLM stages enabled (API key in .env).")
    st.stop()
status = st.multiselect("Status", ["verified", "unverified", "approved", "rejected"], default=["verified", "unverified"])
docs = {d.doc_id: d.name for d in store.documents()}
doc_pick = st.multiselect("Document", sorted(set(docs.get(r.source_doc_id, r.source_doc_id) for r in reqs)))
shown = dedupe([x for x in reqs if x.status.value in status
                and (not doc_pick or docs.get(x.source_doc_id, x.source_doc_id) in doc_pick)])
verified = [ids for r, ids in shown if r.status.value == "verified"]
st.caption(f"{len(shown)} distinct rules ({sum(len(i) for _, i in shown)} before de-duplication); {len(verified)} verified")
if verified and st.button(f"Approve all {len(verified)} verified"):
    for ids in verified:
        for rid in ids:
            approve(store, rid, "officer")
    st.rerun()
for r, ids in shown:
    dup = f" (x{len(ids)})" if len(ids) > 1 else ""
    with st.expander(f"{r.status.value} | {r.parameter} {r.operator.value} {r.value} {r.unit or ''}{dup}"):
        st.markdown(f"> {r.clause_text}\n\n*{r.code_name or ''} p{r.page_no} {r.clause_ref or ''}*")
        a, b = st.columns(2)
        a.json(r.pass_a)
        b.json(r.pass_b or {"note": "no matching second-pass item"})
        c1, c2, c3 = st.columns(3)
        if c1.button("Approve", key=f"ap{r.req_id}"):
            for rid in ids:
                approve(store, rid, "officer")
            st.rerun()
        if c2.button("Reject", key=f"rj{r.req_id}"):
            for rid in ids:
                reject(store, rid, "officer")
            st.rerun()
        nv = c3.text_input("New value", key=f"v{r.req_id}")
        if nv and st.button("Save edit", key=f"e{r.req_id}"):
            edit_value(store, r.req_id, nv, r.unit, "officer")
            st.rerun()
