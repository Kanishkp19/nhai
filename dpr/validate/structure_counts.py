"""XDOC-COUNT: proposed structure counts in the DPR summary vs the estimate's structure totals block."""
from __future__ import annotations

import re

from dpr.db.store import Store
from dpr.models import Category, Evidence, RawIssue, TableRecord
from dpr.validate._util import doc_names

# label keyword -> structure type; ordered so 'light vehicular' is tested before 'vehicular'
TYPES: list[tuple[str, str]] = [("box culvert", "Box culvert"), ("pipe culvert", "Pipe culvert"),
                                ("minor bridge", "Minor bridge"), ("major bridge", "Major bridge"),
                                ("fly", "Flyover"), ("light vehicular", "LVUP"), ("lvup", "LVUP"),
                                ("vehicular underpass", "VUP"), ("vup", "VUP"), ("pedestrian", "PUP")]
_INT = re.compile(r"^\d{1,4}$")
Source = tuple[TableRecord, int, int]      # table, row index, value as int


def _kind(label: str) -> str | None:
    low = label.lower()
    return next((k for kw, k in TYPES if kw in low), None)


def _dpr_proposed(t: TableRecord) -> list[tuple[str, int, int]]:
    """Rows 'label (Nos.) | current | proposed': the last integer cell is the proposed count."""
    out = []
    for i, r in enumerate(t.rows):
        k = _kind(r[0]) if r and "(nos" in r[0].lower() or (r and _kind(r[0]) == "Flyover") else None
        ints = [x.strip() for x in r[1:] if _INT.match(x.strip())]
        if k and len(r) > 1 and ints and not t.sheet:
            out.append((k, i, int(ints[-1])))
    return out


def _estimate_totals(t: TableRecord) -> list[tuple[str, int, int]]:
    """Rows under a row that holds 'Type of Structure' and 'Nos. of Structure' column labels."""
    if not t.sheet:
        return []
    out, ty, nos = [], None, None
    for i, r in enumerate(t.rows):
        lab = [c.strip().lower() for c in r]
        if "type of structure" in lab and any(c.startswith("nos. of structure") for c in lab):
            ty = lab.index("type of structure")
            nos = next(j for j, c in enumerate(lab) if c.startswith("nos. of structure"))
        elif ty is not None and nos is not None and len(r) > nos and _INT.match(r[nos].strip()) and (k := _kind(r[ty])):
            out.append((k, i, int(r[nos])))
    return out


def _ev(store: Store, t: TableRecord, i: int) -> Evidence:
    return Evidence(doc_id=t.doc_id, doc_name=doc_names(store).get(t.doc_id, t.doc_id), page_no=t.page_no, sheet=t.sheet,
                    cell_ref=t.cell_refs[i][0] if t.cell_refs else None, table_ref=(t.sheet or "").strip() or "table row",
                    quote=" | ".join(c for c in t.rows[i] if c)[:300])


def check_structure_counts(store: Store) -> list[RawIssue]:
    """Compare proposed counts per structure type between DPR summary tables and estimate totals.

    Args:
        store: populated store.

    Returns:
        One issue per structure type whose counts differ.
    """
    dpr: dict[str, tuple[TableRecord, int, int]] = {}
    est: dict[str, tuple[TableRecord, int, int]] = {}
    for t in store.tables():
        for k, i, n in _dpr_proposed(t):
            dpr.setdefault(k, (t, i, n))
        for k, i, n in _estimate_totals(t):
            est.setdefault(k, (t, i, n))
    out = []
    for k in sorted(set(dpr) & set(est)):
        (t1, i1, n1), (t2, i2, n2) = dpr[k], est[k]
        if n1 != n2 and t1.doc_id != t2.doc_id:
            out.append(RawIssue(
                check_id="XDOC-COUNT", category=Category.CONSISTENCY,
                summary=f"{k} count differs: {n1} proposed in the DPR summary vs {n2} in the estimate structure totals",
                evidence=[_ev(store, t1, i1), _ev(store, t2, i2)], expected=str(n1), observed=str(n2),
                delta=f"{n2 - n1:+d}", magnitude=abs(n2 - n1) / max(n1, 1),
                action_hint="Reconcile the structure count between the DPR and the cost estimate."))
    return out
