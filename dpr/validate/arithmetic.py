"""Spreadsheet arithmetic: totals, quantity x rate, SUM formulas and error cells."""
from __future__ import annotations

import re

from config.settings import ARITH_ABS_TOL, ARITH_REL_TOL, MAX_EVIDENCE
from dpr.db.store import Store
from dpr.models import Category, Document, DocType, Evidence, RawIssue, TableRecord
from dpr.normalize.units import parse_number
from dpr.validate._util import doc_names

SKIP_HEADER_TOKENS = ("old", "diff")  # legacy / derived columns are not independently summed
_TOTAL = re.compile(r"^\s*(grand\s+|sub[\s-]*)?total\b", re.IGNORECASE)
_QTY, _RATE, _AMT = re.compile(r"quantity|qty"), re.compile(r"\brate\b"), re.compile(r"amount|amt")
MIN_ROWS_FOR_TOTAL = 2


def _num(s: str) -> float | None:
    return parse_number(s) if s and re.fullmatch(r"-?[\d,]*\.?\d+(?:[eE][-+]?\d+)?", s.strip()) else None


def _differs(a: float, b: float) -> bool:
    d = abs(a - b)
    return d > ARITH_ABS_TOL and d > ARITH_REL_TOL * max(abs(a), abs(b))


def _ev(store: Store, t: TableRecord, i: int) -> Evidence:
    row = [c for c in t.rows[i] if c]
    return Evidence(doc_id=t.doc_id, doc_name=doc_names(store).get(t.doc_id, t.doc_id), page_no=t.page_no,
                    sheet=t.sheet, cell_ref=t.cell_refs[i][0] if t.cell_refs else None,
                    table_ref=(t.sheet or "").strip(), quote=" | ".join(row)[:300])


def _is_total_row(row: list[str]) -> bool:
    return any(_TOTAL.match(c) for c in row[:4] if c)


def _total_issue(store: Store, t: TableRecord, i: int, j: int, expected: float, got: float) -> RawIssue:
    col = (t.header[j] or f"column {j + 1}").replace("\n", " ").strip()
    return RawIssue(check_id="ARITH-TOTAL", category=Category.ARITHMETIC,
                    summary=f"Total in sheet '{(t.sheet or '').strip()}' ({col}) does not equal the sum of its rows",
                    evidence=[_ev(store, t, i)], expected=f"{expected:,.2f}", observed=f"{got:,.2f}",
                    delta=f"{got - expected:+,.2f}", magnitude=abs(got - expected),
                    action_hint="Recompute the total or correct the contributing rows.")


def _check_totals(store: Store, t: TableRecord, formula_refs: set[str]) -> list[RawIssue]:
    """Heuristic total-row check; cells that hold a formula are judged by the formula check instead."""
    out, since_last, since_start, totals = [], {}, {}, {}
    for i, row in enumerate(t.rows):
        if _is_total_row(row):
            for j, c in enumerate(row):
                v = _num(c)
                if v is None or len(since_last.get(j, [])) < MIN_ROWS_FOR_TOTAL:
                    continue
                if t.cell_refs and t.cell_refs[i][j] in formula_refs:
                    continue
                if any(tok in t.header[j].lower() for tok in SKIP_HEADER_TOKENS):
                    continue
                cands = [sum(since_last[j]), sum(since_start.get(j, [])), sum(totals.get(j, []))]
                if all(_differs(v, c2) for c2 in cands):
                    out.append(_total_issue(store, t, i, j, cands[0], v))
                totals.setdefault(j, []).append(v)
            since_last = {}
            continue
        for j, c in enumerate(row):
            v = _num(c)
            if v is not None and j > 0:
                since_last.setdefault(j, []).append(v)
                since_start.setdefault(j, []).append(v)
    return out


def _col(t: TableRecord, rx: re.Pattern) -> int | None:
    return next((j for j, h in enumerate(t.header) if rx.search(h.lower())), None)


def _check_qxr(store: Store, t: TableRecord) -> list[RawIssue]:
    q, r, a = _col(t, _QTY), _col(t, _RATE), _col(t, _AMT)
    if None in (q, r, a):
        return []
    out = []
    for i, row in enumerate(t.rows):
        vq, vr, va = _num(row[q]), _num(row[r]), _num(row[a])
        if None in (vq, vr, va) or not (vq and vr):
            continue
        if _differs(vq * vr, va):
            out.append(RawIssue(check_id="ARITH-QxR", category=Category.ARITHMETIC,
                                summary=f"Amount is not quantity x rate in sheet '{(t.sheet or '').strip()}'",
                                evidence=[_ev(store, t, i)], expected=f"{vq * vr:,.2f}", observed=f"{va:,.2f}",
                                delta=f"{va - vq * vr:+,.2f}", magnitude=abs(va - vq * vr),
                                action_hint="Correct the quantity, rate or amount."))
    return out


def check_arithmetic(store: Store) -> list[RawIssue]:
    """ARITH-SUM (total rows) and ARITH-QxR over every spreadsheet table.

    Args:
        store: populated store.

    Returns:
        Raw issues.
    """
    from dpr.validate.formulas import scan_workbook
    xlsx = {d.doc_id: d for d in store.documents() if d.doc_type is DocType.XLSX}
    refs = {did: scan_workbook(store, d)[1] for did, d in xlsx.items()}
    out: list[RawIssue] = []
    for t in store.tables():
        if t.doc_id in xlsx:
            out += _check_totals(store, t, refs[t.doc_id].get(t.sheet or "", set())) + _check_qxr(store, t)
    return out


def check_formulas(store: Store) -> list[RawIssue]:
    """ARITH-SUM from =SUM(...) formulas: recompute from cached values (needs the workbook file)."""
    from dpr.validate.formulas import formula_issues
    out: list[RawIssue] = []
    for d in store.documents():
        if d.doc_type is DocType.XLSX:
            out += formula_issues(store, d)
    return out


def check_cell_errors(store: Store) -> list[RawIssue]:
    """ARITH-ERR: one issue per sheet that holds error literals (#REF!, #N/A ...)."""
    per_sheet: dict[tuple[str, str], list] = {}
    for f in store.facts(attribute="cell_error"):
        per_sheet.setdefault((f.doc_id, f.sheet or ""), []).append(f)
    out = []
    for (doc_id, sheet), facts in per_sheet.items():
        ev = [Evidence(doc_id=doc_id, doc_name=doc_names(store).get(doc_id, doc_id), page_no=f.page_no,
                       sheet=f.sheet, cell_ref=f.cell_ref, quote=f.value_raw, value=f.value_raw)
              for f in facts[:MAX_EVIDENCE]]
        kinds = ", ".join(sorted({f.value_raw for f in facts}))
        out.append(RawIssue(check_id="ARITH-ERR", category=Category.ARITHMETIC,
                            summary=f"Sheet '{sheet.strip()}' has {len(facts)} cell(s) showing {kinds}",
                            evidence=ev, observed=kinds, magnitude=float(len(facts)),
                            action_hint="Repair the broken references before the estimate is relied upon."))
    return out
