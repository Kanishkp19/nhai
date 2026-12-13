"""Streamlit entry: run the pipeline and show KPIs."""
from __future__ import annotations

from pathlib import Path

import streamlit as st

from ui_common import banner, get_store

from dpr.pipeline import run

st.set_page_config(page_title="DPR Review Assistant", layout="wide")
st.title("DPR Review Assistant")
banner()
store = get_store()
root = st.text_input("Data folder", "data")
use_llm = st.checkbox("Use LLM stages (needs API keys in .env)", value=False)
if st.button("Run pipeline", type="primary"):
    with st.status("Running ingest, extract, validate, findings ...") as status:
        s = run(Path(root), use_llm=use_llm)
        status.update(label=f"Done in {s.seconds}s: {s.findings} findings", state="complete")
    st.session_state["summary"] = s
    st.cache_resource.clear()
    store = get_store()
rid = store.latest_run_id()
if rid:
    fs = store.findings(rid)
    cols = st.columns(4)
    for c, sev in zip(cols, ["Critical", "Major", "Minor", "Advisory"]):
        c.metric(sev, sum(f.severity.value == sev for f in fs))
    s = st.session_state.get("summary")
    if s:
        st.caption(f"LLM calls {s.llm_calls}, cache hits {s.cache_hits}, ungrounded dropped {s.dropped_ungrounded}")
        st.write("Checks run (findings per family):", s.check_counts)
        for n in s.notes:
            st.info(n)
else:
    st.info("No run yet. Press Run pipeline.")
