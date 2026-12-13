"""Completeness: empty descriptions, numbering conflicts, dangling references."""
from __future__ import annotations

import re

from dpr.db.store import Store
from dpr.models import Category, DocType, Evidence, RawIssue, TableRecord
from dpr.validate._util import doc_names

_DESC = re.compile(r"description|particulars|item|work", re.IGNORECASE)
_AMT = re.compile(r"amount|amt|cost", re.IGNORECASE)
_SUBEST = re.compile(r"sub[\s-]*estimate\s*no\.?\s*(\d+[A-Za-z]?)(?![.\d])\s*[:\-–]?\s*([^|\n]{3,80})", re.IGNORECASE)
_WORD = re.compile(r"[a-z]{3,}")
JACCARD_MIN = 0.3
MAX_CONFLICTS = 10


def _ev(store: Store, t: TableRecord, i: int) -> Evidence:
    row = [c for c in t.rows[i] if c]
    return Evidence(doc_id=t.doc_id, doc_name=doc_names(store).get(t.doc_id, t.doc_id), page_no=t.page_no,
                    sheet=t.sheet, cell_ref=t.cell_refs[i][0] if t.cell_refs else None,
                    table_ref=(t.sheet or "").strip(), quote=" | ".join(row)[:300])


def _amount(s: str) -> float:
    try:
        return float(s.replace(",", ""))
    except ValueError:
        return 0.0


def check_empty_description(store: Store) -> list[RawIssue]:
    """COMP-EMPTY: spreadsheet rows that carry an amount and a serial number but no description."""
    xlsx = {d.doc_id for d in store.documents() if d.doc_type is DocType.XLSX}
    out = []
    for t in store.tables():
        if t.doc_id not in xlsx or not t.sheet:
            continue
        d = next((j for j, h in enumerate(t.header) if _DESC.search(h)), None)
        a = next((j for j, h in enumerate(t.header) if _AMT.search(h)), None)
        if d is None or a is None:
            continue
        for i, row in enumerate(t.rows):
            if row[0].strip().isdigit() and not row[d].strip() and _amount(row[a]) > 0:
                out.append(RawIssue(check_id="COMP-EMPTY", category=Category.COMPLETENESS,
                                    summary=f"Row {row[0]} in sheet '{t.sheet.strip()}' has an amount but no description",
                                    evidence=[_ev(store, t, i)], observed=f"amount {row[a]}, description blank",
                                    action_hint="Provide the missing description for this cost line."))
    return out


def _words(s: str) -> set[str]:
    return set(_WORD.findall(s.lower()))


def check_numbering(store: Store) -> list[RawIssue]:
    """COMP-NUMBERING: the same 'Sub Estimate No. n' used for different works in different places."""
    seen: dict[str, list[tuple[str, Evidence]]] = {}
    for d in store.documents():
        if d.doc_type is not DocType.XLSX:
            continue
        for p in store.pages(d.doc_id):
            for line in p.text.splitlines():
                m = _SUBEST.search(line)
                if m:
                    ev = Evidence(doc_id=d.doc_id, doc_name=d.name, page_no=p.page_no, sheet=p.sheet,
                                  quote=line[:300], value=f"No. {m[1]}")
                    seen.setdefault(m[1].upper(), []).append((m[2], ev))
    out = []
    for num, items in seen.items():
        base = items[0]
        for name, ev in items[1:]:
            wa, wb = _words(base[0]), _words(name)
            if wa and wb and len(wa & wb) / len(wa | wb) < JACCARD_MIN:
                out.append(RawIssue(check_id="COMP-NUMBERING", category=Category.COMPLETENESS,
                                    summary=f"'Sub Estimate No. {num}' refers to different works: "
                                            f"'{base[0].strip()}' vs '{name.strip()}'",
                                    evidence=[base[1], ev], expected=base[0].strip(), observed=name.strip(),
                                    action_hint="Harmonise sub-estimate numbering between the recap and the sheets."))
                break
    return out[:MAX_CONFLICTS]
