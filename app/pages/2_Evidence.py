"""Evidence viewer: page text with the quote highlighted, plus a rendered snippet."""
import html
import re

import streamlit as st

from ui_common import banner, get_store

from dpr.ingest.pdf_reader import render_snippet
from dpr.models import DocType

st.title("Evidence viewer")
banner()
store = get_store()
docs = store.documents()
q = st.query_params
fs = store.findings()
labels = {f"{f.severity.value} | {f.title[:80]}": f for f in fs}
pick = st.selectbox("Finding", ["-"] + list(labels))
if pick != "-":
    f = labels[pick]
    ev = st.radio("Evidence", range(len(f.evidence)), format_func=lambda i: f"{f.evidence[i].doc_name} p{f.evidence[i].page_no}")
    e = f.evidence[ev]
    doc = next(d for d in docs if d.doc_id == e.doc_id)
    page = store.get_page(e.doc_id, e.page_no)
    text = html.escape(page.text if page else "")
    words = [re.escape(html.escape(w)) for w in e.quote.split()]
    if words:
        text = re.sub(r"\s+".join(words), lambda m: f"<mark>{m.group(0)}</mark>", text, count=1)
    st.markdown(f"<pre style='white-space:pre-wrap'>{text}</pre>", unsafe_allow_html=True)
    if doc.doc_type is DocType.PDF:
        img = render_snippet(doc, e.page_no, e.quote)
        if img:
            st.image(str(img))
