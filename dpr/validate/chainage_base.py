"""CH-BASE: a 'chainage' column written as plain metres that cannot be placed inside the project extent."""
from __future__ import annotations

import re

from config.settings import MAX_EVIDENCE
from dpr.db.store import Store
from dpr.models import Category, Evidence, RawIssue, TableRecord
from dpr.validate._util import doc_names, majority_extent

_PLAIN_M = re.compile(r"^\s*(\d{1,6})(?:\.\d+)?\s*[A-Za-z]{0,2}\s*$")     # "962", "100 A", "320D"
OUT_SHARE_MIN = 0.7          # share of filled cells that must fall outside the extent
MIN_CELLS = 5
SAMPLE_ROWS = 3
EXTENT_MARGIN_M = 1000.0
MAX_HEADER_CHARS = 40       # longer 'headers' are table titles that merely mention chainage


def _plain_values(t: TableRecord, col: int) -> list[tuple[int, float]]:
    out = []
    for i, r in enumerate(t.rows):
        m = _PLAIN_M.match(r[col] or "")
        if m:
            out.append((i, float(m.group(1))))
    return out


def _filled(t: TableRecord, col: int) -> int:
    return sum(1 for r in t.rows if (r[col] or "").strip() not in ("", "-"))


def _issue(store: Store, t: TableRecord, cols: dict[int, list[tuple[int, float]]], ext: tuple[float, float]) -> RawIssue:
    names, ev, ranges = doc_names(store), [], []
    for col, vals in cols.items():
        ev += [Evidence(doc_id=t.doc_id, doc_name=names.get(t.doc_id, t.doc_id), page_no=t.page_no, sheet=t.sheet,
                        cell_ref=t.cell_refs[i][col] if t.cell_refs and len(t.cell_refs[i]) > col else None,
                        table_ref=(t.sheet or "").strip(), quote=t.rows[i][col].strip()) for i, _ in vals[:SAMPLE_ROWS]]
        ranges.append(f"'{' '.join(t.header[col].split())}' {min(v for _, v in vals):g}-{max(v for _, v in vals):g} m")
    return RawIssue(
        check_id="CH-BASE", category=Category.CHAINAGE,
        summary=f"Sheet '{(t.sheet or '').strip()}' gives chainage as plain metres ({'; '.join(ranges)}) that do not fit the project extent",
        evidence=ev[:MAX_EVIDENCE], expected=f"chainage within {ext[0] / 1000:.3f} to {ext[1] / 1000:.3f} km, as km+m",
        observed="; ".join(ranges) + ", no equation to design chainage",
        action_hint="State the chainage base of these columns or convert them to the design chainage.")


def check_chainage_base(store: Store) -> list[RawIssue]:
    """Flag chainage columns in a base that cannot be reconciled with the majority project extent.

    Args:
        store: populated store.

    Returns:
        One issue per offending table (all its offending columns together).
    """
    ext = majority_extent(store)
    if not ext:
        return []
    out = []
    for t in store.tables():
        cols = {}
        for col, h in enumerate(t.header):
            if "chainage" not in h.lower() or len(h) > MAX_HEADER_CHARS:
                continue
            vals = _plain_values(t, col)
            outside = [x for x in vals if not ext[0] - EXTENT_MARGIN_M <= x[1] <= ext[1] + EXTENT_MARGIN_M]
            if len(vals) >= MIN_CELLS and len(outside) / max(_filled(t, col), 1) >= OUT_SHARE_MIN:
                cols[col] = outside
        if cols:
            out.append(_issue(store, t, cols, ext))
    return out
