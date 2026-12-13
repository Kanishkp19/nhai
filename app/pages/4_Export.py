"""Download the XLSX / HTML / PDF reports."""
import streamlit as st

from ui_common import banner, get_store

from config.settings import OUT_DIR

from dpr.export.excel import export_findings_xlsx
from dpr.export.report import export_html, export_pdf

st.title("Export")
banner()
store = get_store()
rid = store.latest_run_id()
if not rid:
    st.info("Run the pipeline first.")
    st.stop()
x = export_findings_xlsx(store, rid, OUT_DIR / f"{rid}.xlsx")
h = export_html(store, rid, OUT_DIR / f"{rid}.html")
st.download_button("Download XLSX", x.read_bytes(), file_name=x.name)
st.download_button("Download HTML", h.read_bytes(), file_name=h.name)
try:
    p = export_pdf(store, rid, OUT_DIR / f"{rid}.pdf")
    st.download_button("Download PDF", p.read_bytes(), file_name=p.name)
except (RuntimeError, ValueError, OSError) as e:
    st.warning(f"PDF export unavailable: {e}")
