"""Detect tables of chainage ranges (From/To) and turn them into RangeTable + facts."""
from __future__ import annotations

import hashlib
import re

from config.settings import RANGE_MIN_ROWS
from dpr.extract.logical import LogicalTable, logical_tables, row_evidence
from dpr.models import (Chainage, Document, Extractor, Fact, RangeRow, RangeTable, TableRecord)
from dpr.normalize.chainage import CH_PATTERN, parse_chainage
from dpr.normalize.units import parse_number

_CH_HEADER = re.compile(r"chainage|station|\bch\b", re.IGNORECASE)
_FULL = 0.6
LEN_VALUE_MATCH = 0.6     # share of rows where a column equals To-From for it to count as the length column
_TOTAL = re.compile(r"^\s*(grand\s+)?total", re.IGNORECASE)


def _cell_ch(cell: str, header: str) -> Chainage | None:
    if CH_PATTERN.fullmatch(cell.strip()) or CH_PATTERN.search(cell):
        return parse_chainage(cell, header)
    return None


def chainage_cols(t: TableRecord) -> list[int]:
    cols = []
    for j in range(len(t.rows[0])):
        vals = [r[j] for r in t.rows if r[j].strip()]
        if not vals:
            continue
        hits = sum(1 for v in vals if CH_PATTERN.fullmatch(v.strip()))
        if hits / len(vals) >= _FULL and hits >= 2:
            cols.append(j)
    return cols


def _length_col(t: TableRecord, ch_cols: list[int]) -> tuple[int | None, float]:
    for j, h in enumerate(t.header):
        if "length" in h.lower() and j not in ch_cols:
            return j, 1000.0 if re.search(r"\bkm\b", h, re.IGNORECASE) else 1.0
    return _length_col_by_values(t, ch_cols)


def _length_col_by_values(t: TableRecord, ch_cols: list[int]) -> tuple[int | None, float]:
    """No header says 'length': take the numeric column whose values mostly equal To - From (metres)."""
    if len(ch_cols) < 2:
        return None, 1.0
    spans = []
    for r in t.rows:
        if len(r) <= max(ch_cols[:2]):  # ragged row from a PDF table: no span
            spans.append(None)
            continue
        a, b = (_cell_ch(r[j], t.header[j] if j < len(t.header) else "") for j in ch_cols[:2])
        spans.append(abs(b.metres - a.metres) if a and b else None)
    for j in range(len(t.rows[0])):
        if j in ch_cols:
            continue
        pairs = [(parse_number(r[j]), sp) for r, sp in zip(t.rows, spans) if sp and parse_number(r[j]) is not None]
        if len(pairs) >= 3 and sum(abs(v - sp) <= max(1.0, 0.1 * sp) for v, sp in pairs) / len(pairs) >= LEN_VALUE_MATCH:
            return j, 1.0
    return None, 1.0


def _label_col(t: TableRecord, ch_cols: list[int], len_col: int | None) -> int | None:
    for j in range(len(t.rows[0])):
        if j in ch_cols or j == len_col:
            continue
        vals = [r[j] for r in t.rows if r[j]]
        if vals and sum(parse_number(v) is None for v in vals) / len(vals) >= _FULL:
            return j
    return None


def _total_of(row: list[str], len_col: int | None) -> float | None:
    if len_col is not None and parse_number(row[len_col]) is not None:
        return parse_number(row[len_col])
    nums = [parse_number(c) for c in row if c and parse_number(c) is not None]
    return nums[-1] if nums else None


def _build(doc: Document, lt: LogicalTable) -> RangeTable | None:
    t = lt.rec
    if not t.rows or len(t.rows) < RANGE_MIN_ROWS:
        return None
    cols = chainage_cols(t)
    if len(cols) < 2:
        return None
    a, b = cols[0], cols[1]
    len_col, mult = _length_col(t, cols)
    lab = _label_col(t, cols, len_col)
    rows, total, total_ev = [], None, None
    for i, r in enumerate(t.rows):
        if any(_TOTAL.match(c) for c in r if c):
            total, total_ev = _total_of(r, len_col), row_evidence(doc, lt, i)
            continue
        ha = t.header[a] if a < len(t.header) else ""
        hb = t.header[b] if b < len(t.header) else ""
        ca, cb = parse_chainage(r[a], ha), parse_chainage(r[b], hb)
        if not ca or not cb:
            continue
        ln = parse_number(r[len_col]) if len_col is not None else None
        qcols = [c for c in (a, b, len_col, lab) if c is not None]
        rows.append(RangeRow(row_idx=i, ch_from=ca, ch_to=cb, length_stated_m=ln * mult if ln is not None else None,
                             label=r[lab] if lab is not None else None,
                             evidence=row_evidence(doc, lt, i, sorted(qcols))))
    if len(rows) < RANGE_MIN_ROWS:
        return None
    if total is not None and len_col is not None:
        total *= mult
    return RangeTable(table_id=t.table_id, doc_id=doc.doc_id, caption=t.caption, rows=rows,
                      total_stated_m=total, total_evidence=total_ev)


def detect_range_tables(docs: list[Document], tables: list[TableRecord]) -> list[RangeTable]:
    """Find chainage-range tables across documents.

    Args:
        docs: documents (for names).
        tables: all stored tables.

    Returns:
        RangeTables (page-split tables are merged first).
    """
    by_doc = {d.doc_id: d for d in docs}
    out = []
    for lt in logical_tables(tables):
        doc = by_doc.get(lt.rec.doc_id)
        rt = _build(doc, lt) if doc else None
        if rt:
            out.append(rt)
    return out


def label_sums(rt: RangeTable) -> dict[str, float]:
    """Sum of (to - from) per label."""
    sums: dict[str, float] = {}
    for r in rt.rows:
        sums[r.label or ""] = sums.get(r.label or "", 0.0) + (r.ch_to.metres - r.ch_from.metres)
    return sums


def _fid(*parts: object) -> str:
    return hashlib.sha1("|".join(map(str, parts)).encode()).hexdigest()[:12]


def range_table_facts(rt: RangeTable) -> list[Fact]:
    """Extent, total and per-label length facts for one range table."""
    first, last = rt.rows[0], rt.rows[-1]
    lo = min(r.ch_from.metres for r in rt.rows)
    hi = max(r.ch_to.metres for r in rt.rows)
    base = dict(doc_id=rt.doc_id, page_no=first.evidence.page_no, sheet=first.evidence.sheet,
                table_id=rt.table_id, extractor=Extractor.TABLE)
    cap = (rt.caption or "range table")[:80]
    facts = [Fact(fact_id=_fid(rt.table_id, "extent"), subject=cap, attribute="range_extent",
                  value_raw=f"{lo:.0f}-{hi:.0f}", value_num=hi - lo,
                  ch_from=first.ch_from.model_copy(update={"metres": lo}),
                  ch_to=last.ch_to.model_copy(update={"metres": hi}), quote=first.evidence.quote,
                  **base)]
    if rt.total_stated_m is not None and rt.total_evidence:
        facts.append(Fact(fact_id=_fid(rt.table_id, "total"), subject=cap, attribute="range_total",
                          value_raw=str(rt.total_stated_m), value_num=rt.total_stated_m, unit="m",
                          quote=rt.total_evidence.quote, **{**base, "page_no": rt.total_evidence.page_no}))
    for lab, s in label_sums(rt).items():
        facts.append(Fact(fact_id=_fid(rt.table_id, "lab", lab), subject=lab or cap, attribute="range_length_sum",
                          value_raw=f"{s:.3f}", value_num=s, unit="m", quote=first.evidence.quote, **base))
    return facts
