"""XLSX -> one Page (text) + one TableRecord per sheet, plus cell-error facts."""
from __future__ import annotations

import hashlib

import openpyxl
from openpyxl.utils import get_column_letter

from config.settings import HEADER_SCAN_ROWS, SHEET_TEXT_CAP
from dpr.log import get_logger
from dpr.models import Document, Extractor, Fact, Page, TableRecord, TextSource

log = get_logger(__name__)
ERROR_LITERALS = {"#REF!", "#N/A", "#DIV/0!", "#VALUE!", "#NAME?", "#NUM!", "#NULL!"}
MIN_HEADER_STRINGS = 3


def _s(v: object) -> str:
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


def _is_num(v: object) -> bool:
    if isinstance(v, (int, float)):
        return True
    try:
        float(str(v).replace(",", ""))
        return True
    except ValueError:
        return False


def find_header_row(rows: list[tuple]) -> int | None:
    """Index of the first row (in the top scan window) with >= 3 non-numeric strings."""
    for i, r in enumerate(rows[:HEADER_SCAN_ROWS]):
        strs = [c for c in r if isinstance(c, str) and c.strip() and not _is_num(c)]
        if len(strs) >= MIN_HEADER_STRINGS:
            return i
    return None


def sheet_to_text(rows: list[tuple], max_chars: int = SHEET_TEXT_CAP) -> str:
    """Rows -> lines of non-empty cells joined with ' | '."""
    out, n = [], 0
    for r in rows:
        line = " | ".join(_s(c) for c in r if _s(c))
        if line:
            out.append(line)
            n += len(line) + 1
            if n > max_chars:
                break
    return "\n".join(out)


def formula_map(path: str, sheet: str) -> dict[str, str]:
    """A1 -> formula text for formula cells of one sheet (loads the workbook non-read-only)."""
    wb = openpyxl.load_workbook(path, data_only=False)
    try:
        ws = wb[sheet]
        return {c.coordinate: c.value for row in ws.iter_rows() for c in row
                if isinstance(c.value, str) and c.value.startswith("=")}
    finally:
        wb.close()


def _error_facts(doc: Document, sheet: str, idx: int, rows: list[tuple]) -> list[Fact]:
    facts = []
    for ri, r in enumerate(rows, 1):
        for ci, c in enumerate(r, 1):
            if isinstance(c, str) and c.strip() in ERROR_LITERALS:
                ref = f"{get_column_letter(ci)}{ri}"
                fid = hashlib.sha1(f"{doc.doc_id}{sheet}{ref}".encode()).hexdigest()[:12]
                facts.append(Fact(fact_id=fid, doc_id=doc.doc_id, page_no=idx, sheet=sheet, cell_ref=ref,
                                  subject=sheet.strip(), attribute="cell_error", value_raw=c.strip(),
                                  quote=c.strip(), extractor=Extractor.TABLE))
    return facts


def _table(doc: Document, sheet: str, idx: int, rows: list[tuple]) -> TableRecord | None:
    h = find_header_row(rows)
    if h is None:
        return None
    width = max((len(r) for r in rows[h:]), default=0)
    body, refs = [], []
    for ri in range(h + 1, len(rows)):
        r = rows[ri]
        if not any(_s(c) for c in r):
            continue
        body.append([_s(c) for c in r] + [""] * (width - len(r)))
        refs.append([f"{get_column_letter(ci)}{ri + 1}" for ci in range(1, width + 1)])
    header = [_s(c) for c in rows[h]] + [""] * (width - len(rows[h]))
    tid = hashlib.sha1(f"{doc.doc_id}{sheet}".encode()).hexdigest()[:12]
    return TableRecord(table_id=tid, doc_id=doc.doc_id, page_no=idx, sheet=sheet, caption=sheet.strip(),
                       header=header, rows=body, cell_refs=refs)


def read_workbook(doc: Document) -> tuple[list[Page], list[TableRecord], list[Fact]]:
    """Read all sheets with cached values.

    Args:
        doc: XLSX document.

    Returns:
        (pages, tables, error facts).
    """
    wb = openpyxl.load_workbook(doc.path, read_only=True, data_only=True)
    pages, tables, facts = [], [], []
    try:
        for idx, name in enumerate(wb.sheetnames, 1):
            rows = [tuple(r) for r in wb[name].iter_rows(values_only=True)]
            while rows and not any(_s(c) for c in rows[-1]):
                rows.pop()
            text = sheet_to_text(rows)
            pages.append(Page(doc_id=doc.doc_id, page_no=idx, sheet=name, text=text,
                              source=TextSource.CELL, char_count=len(text)))
            facts += _error_facts(doc, name, idx, rows)
            t = _table(doc, name, idx, rows)
            if t:
                tables.append(t)
    finally:
        wb.close()
    return pages, tables, facts
