"""Merge page-split tables into logical tables and build row evidence."""
from __future__ import annotations

from dataclasses import dataclass, field

from dpr.models import Document, Evidence, TableRecord


@dataclass
class LogicalTable:
    """A table possibly spanning pages; ``pages[i]``/``refs[i]`` locate row i."""
    rec: TableRecord
    pages: list[int] = field(default_factory=list)
    refs: list[str | None] = field(default_factory=list)


def _same_header(a: TableRecord, b: TableRecord) -> bool:
    return bool(b.header) is False or (a.header == b.header)


def logical_tables(tables: list[TableRecord]) -> list[LogicalTable]:
    """Concatenate consecutive-page tables of one doc that share a header (or have none).

    Args:
        tables: ordered tables (as returned by ``Store.tables``).

    Returns:
        Logical tables; xlsx tables pass through unchanged.
    """
    out: list[LogicalTable] = []
    for t in tables:
        refs = [r[0] if r else None for r in (t.cell_refs or [])] or [None] * len(t.rows)
        cur = out[-1] if out else None
        cont = (cur and t.sheet is None and cur.rec.sheet is None and cur.rec.doc_id == t.doc_id
                and t.page_no - cur.pages[-1] == 1 and len(t.rows[0]) == len(cur.rec.rows[0])
                and _same_header(cur.rec, t))
        if cont:
            cur.rec.rows.extend(t.rows)
            cur.pages += [t.page_no] * len(t.rows)
            cur.refs += refs
        else:
            rec = t.model_copy(deep=True)
            out.append(LogicalTable(rec, [t.page_no] * len(t.rows), refs))
    return out


def row_quote(row: list[str], cols: list[int] | None = None, sep: str = " ") -> str:
    """Join selected non-empty cells of a row."""
    cells = [row[i] for i in (cols if cols is not None else range(len(row))) if i < len(row) and row[i]]
    return sep.join(cells)


def row_evidence(doc: Document, lt: LogicalTable, i: int, cols: list[int] | None = None,
                 value: str | None = None) -> Evidence:
    """Evidence for row ``i`` of a logical table, quoting the selected columns."""
    sep = " | " if lt.rec.sheet else " "
    return Evidence(doc_id=doc.doc_id, doc_name=doc.name, page_no=lt.pages[i], sheet=lt.rec.sheet,
                    cell_ref=lt.refs[i], table_ref=lt.rec.caption or "table row",
                    quote=row_quote(lt.rec.rows[i], cols, sep)[:300] or "(empty row)", value=value)
