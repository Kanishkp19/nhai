"""Generic table-derived facts: label/value rows and list-row counts (PDF tables only)."""
from __future__ import annotations

import hashlib
import re

from dpr.db.store import Store
from dpr.extract.logical import LogicalTable, logical_tables, row_quote
from dpr.models import DocType, Extractor, Fact
from dpr.normalize.chainage import CH_PATTERN
from dpr.normalize.units import parse_number

_VAL = re.compile(r"^\s*(?:rs\.?\s*)?(-?\d[\d,]*(?:\.\d+)?)\s*(?:nos\.?|cr\.?|km|m)?\b", re.IGNORECASE)
_SERIAL = re.compile(r"^\d{1,3}\.?$")
MIN_LIST_ROWS = 2
_CLAUSE_CAPTION = re.compile(r"^\s*\d+(?:\.\d+)+\.?\s+[A-Za-z]")  # a numbered clause heading, e.g. "2.9.2 Vehicle ..."
MAX_LABEL = 70
_NUMBERING = re.compile(r"^\s*(?:table\s+)?[\d.\-]+\s+", re.IGNORECASE)


def _fid(*p: object) -> str:
    return hashlib.sha1("|".join(map(str, p)).encode()).hexdigest()[:12]


def clean_label(s: str) -> str:
    """Strip numbering and unit hints from a label."""
    s = _NUMBERING.sub("", s.strip())
    return re.sub(r"\s+", " ", s)[:MAX_LABEL]


def _value(cell: str) -> float | None:
    if not cell or CH_PATTERN.search(cell):
        return None
    m = _VAL.match(cell)
    return parse_number(m[1]) if m else None


def _label_value_facts(lt: LogicalTable) -> list[Fact]:
    out = []
    for i, row in enumerate(lt.rec.rows):
        label = row[0].strip()
        if not label or _SERIAL.match(label) or _value(label) is not None or len(row) < 2:
            continue
        nums = [(j, _value(c)) for j, c in enumerate(row[1:], 1) if _value(c) is not None]
        if not nums:
            continue
        j, v = nums[-1]
        raw = row[j].strip()
        out.append(Fact(fact_id=_fid(lt.rec.table_id, i, "lv"), doc_id=lt.rec.doc_id, page_no=lt.pages[i],
                        table_id=lt.rec.table_id, row_idx=i, subject=clean_label(label), attribute="value",
                        value_raw=raw, value_num=v, quote=row_quote(row)[:300], extractor=Extractor.TABLE))
    return out


def _list_count_fact(lt: LogicalTable) -> list[Fact]:
    t = lt.rec
    serials = [r[0] for r in t.rows if r and _SERIAL.match(r[0].strip())]
    cap = t.caption or ""
    if len(serials) < MIN_LIST_ROWS or len(serials) < 0.8 * len(t.rows) or not _CLAUSE_CAPTION.match(cap):
        return []
    return [Fact(fact_id=_fid(t.table_id, "cnt"), doc_id=t.doc_id, page_no=lt.pages[0], table_id=t.table_id,
                 subject=clean_label(cap), attribute="row_count", value_raw=str(len(serials)),
                 value_num=float(len(serials)), quote=row_quote(t.rows[0])[:300], extractor=Extractor.TABLE)]


def table_facts(store: Store) -> list[Fact]:
    """Label/value and list-count facts from every PDF table.

    Args:
        store: populated store.

    Returns:
        Facts with extractor=TABLE.
    """
    pdf = {d.doc_id for d in store.documents() if d.doc_type is DocType.PDF}
    out: list[Fact] = []
    for lt in logical_tables([t for t in store.tables() if t.doc_id in pdf]):
        if not lt.rec.rows:
            continue
        out += _label_value_facts(lt) + _list_count_fact(lt)
    return out
