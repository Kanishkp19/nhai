"""Findings -> XLSX (Findings, Evidence, Rules, RunInfo)."""
from __future__ import annotations

import json
from pathlib import Path

import openpyxl

from dpr.db.store import Store

BANNER = "Machine-generated - FOR OFFICER REVIEW"


def export_findings_xlsx(store: Store, run_id: str, out: Path) -> Path:
    """Write the workbook.

    Args:
        store: store.
        run_id: run to export.
        out: output path.

    Returns:
        ``out``.
    """
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Findings"
    ws.append([BANNER])
    ws.append(["ID", "Severity", "Category", "Check", "Title", "Description", "Suggested action", "Expected",
               "Observed", "Delta", "Status", "Officer note", "Wording"])
    ev = wb.create_sheet("Evidence")
    ev.append([BANNER])
    ev.append(["Finding", "#", "Document", "Page", "Sheet", "Cell", "Table", "Quote", "Verified"])
    for f in store.findings(run_id):
        ws.append([f.finding_id, f.severity.value, f.category.value, f.check_id, f.title, f.description,
                   f.suggested_action, f.expected, f.observed, f.delta, f.status, f.officer_note, f.wording_source])
        for i, e in enumerate(f.evidence, 1):
            ev.append([f.finding_id, i, e.doc_name, e.page_no, e.sheet, e.cell_ref, e.table_ref, e.quote,
                       "yes" if e.quote_verified else "no"])
    rl = wb.create_sheet("Rules")
    rl.append([BANNER])
    rl.append(["ID", "Status", "Parameter", "Operator", "Value", "Unit", "Clause", "Page", "Reviewed by"])
    for r in store.requirements():
        rl.append([r.req_id, r.status.value, r.parameter, r.operator.value, str(r.value), r.unit, r.clause_text,
                   r.page_no, r.reviewed_by])
    ri = wb.create_sheet("RunInfo")
    row = next((r for r in store.runs() if r["run_id"] == run_id), None)
    ri.append(["run_id", run_id])
    if row:
        for k in ("started_at", "finished_at", "data_root", "llm_calls", "cache_hits"):
            ri.append([k, row[k]])
        ri.append(["notes", json.dumps(json.loads(row["notes"] or "{}"))[:2000]])
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    return out
