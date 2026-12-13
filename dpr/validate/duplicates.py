"""Duplicate rows: same content (apart from the serial number) in one list."""
from __future__ import annotations

from config.settings import MAX_EVIDENCE
from dpr.db.store import Store
from dpr.extract.logical import logical_tables, row_evidence
from dpr.extract.range_tables import chainage_cols
from dpr.models import Category, DocType, RawIssue

MIN_CELLS = 3


def check_duplicates(store: Store) -> list[RawIssue]:
    """DUP-ITEM: rows of a chainage-keyed list that repeat another row exactly (ignoring Sr. No.)."""
    docs = {d.doc_id: d for d in store.documents() if d.doc_type is DocType.PDF}
    out: list[RawIssue] = []
    for lt in logical_tables([t for t in store.tables() if t.doc_id in docs]):
        if not lt.rec.rows or not chainage_cols(lt.rec):
            continue
        seen: dict[tuple, int] = {}
        for i, row in enumerate(lt.rec.rows):
            key = tuple(c for c in row[1:] if c)
            if len(key) < MIN_CELLS:
                continue
            if key in seen:
                d = docs[lt.rec.doc_id]
                out.append(RawIssue(check_id="DUP-ITEM", category=Category.DUPLICATE,
                                    summary=f"Row repeated in '{(lt.rec.caption or 'list')[:60]}'",
                                    evidence=[row_evidence(d, lt, seen[key]), row_evidence(d, lt, i)],
                                    observed="identical row appears twice",
                                    action_hint="Remove the duplicate entry or correct its chainage."))
            else:
                seen[key] = i
    return out[:MAX_EVIDENCE * 5]
