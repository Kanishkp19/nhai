"""Recompute =SUM(...) / a+b+c formulas from cached values."""
from __future__ import annotations

import re

import openpyxl
from openpyxl.utils import range_boundaries

from config.settings import MAX_EVIDENCE
from dpr.db.store import Store
from dpr.log import get_logger
from dpr.models import Category, Document, Evidence, RawIssue
from dpr.normalize.units import parse_number
from dpr.validate._util import doc_names

log = get_logger(__name__)
_SUM = re.compile(r"^=\s*SUM\(\s*([A-Z]+\d+:[A-Z]+\d+(?:\s*,\s*[A-Z]+\d+:[A-Z]+\d+)*)\s*\)$", re.IGNORECASE)
_PLUS = re.compile(r"^=\s*([A-Z]+\d+(?:\s*\+\s*[A-Z]+\d+)+)$", re.IGNORECASE)
ABS_TOL, REL_TOL = 1.0, 1e-6
MAX_PER_SHEET = 5


def _cells(expr: str) -> list[str]:
    from openpyxl.utils import get_column_letter
    out = []
    for part in re.split(r"\s*[,+]\s*", expr):
        if ":" in part:
            c1, r1, c2, r2 = range_boundaries(part.upper())
            out += [f"{get_column_letter(c)}{r}" for r in range(r1, r2 + 1) for c in range(c1, c2 + 1)]
        else:
            out.append(part.upper())
    return out


def _vals(ws_vals, refs: list[str]) -> float:  # noqa: ANN001
    tot = 0.0
    for r in refs:
        v = ws_vals[r].value
        tot += float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else (parse_number(str(v)) or 0.0 if v else 0.0)
    return tot


def _sheet_issues(store: Store, doc: Document, ws_f, ws_v, name: str, idx: int,  # noqa: ANN001
                  refs: set[str]) -> list[RawIssue]:
    out = []
    for row in ws_f.iter_rows():
        for c in row:
            if not (isinstance(c.value, str) and c.value.startswith("=")):
                continue
            refs.add(c.coordinate)
            m = _SUM.match(c.value) or _PLUS.match(c.value)
            cached = ws_v[c.coordinate].value
            if not m or not isinstance(cached, (int, float)):
                continue
            exp = _vals(ws_v, _cells(m.group(1)))
            if abs(exp - cached) > ABS_TOL and abs(exp - cached) > REL_TOL * max(abs(exp), abs(cached)):
                page = store.get_page(doc.doc_id, idx)
                line = next((ln for ln in (page.text if page else "").splitlines() if f"{cached}" in ln or f"{int(cached)}" in ln), "")
                out.append(RawIssue(
                    check_id="ARITH-SUM", category=Category.ARITHMETIC,
                    summary=f"Formula {c.value} in sheet '{name.strip()}' cell {c.coordinate} does not match its inputs",
                    evidence=[Evidence(doc_id=doc.doc_id, doc_name=doc.name, page_no=idx, sheet=name, cell_ref=c.coordinate,
                                       quote=(line or str(cached))[:300], value=str(cached))],
                    expected=f"{exp:,.2f}", observed=f"{cached:,.2f}", delta=f"{cached - exp:+,.2f}",
                    magnitude=abs(cached - exp)))
    return out[:MAX_PER_SHEET]


def scan_workbook(store: Store, doc: Document) -> tuple[list[RawIssue], dict[str, set[str]]]:
    """SUM-formula mismatches and the set of formula cells per sheet (cached per store)."""
    cache = store.__dict__.setdefault("_formula_scan", {})
    if doc.doc_id in cache:
        return cache[doc.doc_id]
    out: list[RawIssue] = []
    refs: dict[str, set[str]] = {}
    try:
        wf = openpyxl.load_workbook(doc.path, data_only=False)
        wv = openpyxl.load_workbook(doc.path, data_only=True)
    except (OSError, KeyError, ValueError) as e:
        log.warning("formula check skipped for %s: %s", doc.name, e)
        cache[doc.doc_id] = ([], {})
        return cache[doc.doc_id]
    try:
        for idx, name in enumerate(wf.sheetnames, 1):
            refs[name] = set()
            out += _sheet_issues(store, doc, wf[name], wv[name], name, idx, refs[name])
    finally:
        wf.close()
        wv.close()
    cache[doc.doc_id] = (out, refs)
    return cache[doc.doc_id]


def formula_issues(store: Store, doc: Document) -> list[RawIssue]:
    """SUM-formula mismatches for one workbook (cached vs recomputed)."""
    return scan_workbook(store, doc)[0]
