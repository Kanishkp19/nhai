"""HTML report (and PDF via PyMuPDF Story)."""
from __future__ import annotations

import html
from pathlib import Path

import pymupdf

from dpr.db.store import Store
from dpr.models import Severity

ORDER = [Severity.CRITICAL, Severity.MAJOR, Severity.MINOR, Severity.ADVISORY]
COLORS = {"Critical": "#b3261e", "Major": "#c75a00", "Minor": "#8a6d00", "Advisory": "#4a5568"}
CSS = ("body{font-family:Arial,sans-serif;font-size:11pt}h1{font-size:18pt}.banner{background:#fff3cd;padding:6px}"
       ".f{border:1px solid #ccc;margin:8px 0;padding:6px}.sev{color:#fff;padding:1px 6px;border-radius:3px}"
       "blockquote{margin:2px 0 2px 12px;color:#333;font-size:10pt}")


def render_html(store: Store, run_id: str) -> str:
    """Self-contained HTML report with evidence quotes and the review banner."""
    fs = sorted(store.findings(run_id), key=lambda f: ORDER.index(f.severity))
    parts = [f"<html><head><meta charset='utf-8'><style>{CSS}</style></head><body>",
             "<h1>DPR Review Assistant - Findings</h1>",
             "<p class='banner'><b>Machine-generated observations - FOR OFFICER REVIEW.</b></p>",
             f"<p>Run {html.escape(run_id)}: {len(fs)} findings.</p>"]
    for f in fs:
        parts.append(f"<div class='f'><span class='sev' style='background:{COLORS[f.severity.value]}'>{f.severity.value}</span> "
                     f"<b>{html.escape(f.title)}</b> <i>({f.check_id})</i><p>{html.escape(f.description)}</p>"
                     f"<p><b>Suggested action:</b> {html.escape(f.suggested_action)}</p>")
        for e in f.evidence:
            loc = f"{e.doc_name}, " + (f"sheet {e.sheet.strip()} {e.cell_ref or ''}" if e.sheet else f"page {e.page_no}")
            ok = "" if e.quote_verified else " [unverified]"
            parts.append(f"<blockquote>{html.escape(loc)}{ok}: &ldquo;{html.escape(e.quote)}&rdquo;</blockquote>")
        parts.append("</div>")
    return "".join(parts) + "</body></html>"


def export_html(store: Store, run_id: str, out: Path) -> Path:
    """Write the HTML report."""
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_html(store, run_id), encoding="utf-8")
    return out


def export_pdf(store: Store, run_id: str, out: Path) -> Path:
    """Write a PDF rendered from the HTML (PyMuPDF Story)."""
    out.parent.mkdir(parents=True, exist_ok=True)
    story = pymupdf.Story(html=render_html(store, run_id))
    writer = pymupdf.DocumentWriter(str(out))
    mediabox = pymupdf.paper_rect("a4")
    where = mediabox + (36, 36, -36, -36)
    more = True
    while more:
        dev = writer.begin_page(mediabox)
        more, _ = story.place(where)
        story.draw(dev)
        writer.end_page()
    writer.close()
    return out
