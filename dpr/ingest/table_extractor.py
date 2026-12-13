"""PDF table extraction: PyMuPDF find_tables with a layout-text fallback."""
from __future__ import annotations

import hashlib
import re

import pymupdf

from config.settings import (COL_GAP_PT, OCR_MIN_CHARS, ROW_Y_TOL, TABLE_DOC_CATEGORIES_SKIP,
                             TABLE_MAX_BYTES_PER_PAGE, TABLE_PAGE_CAP)
from dpr.log import get_logger
from dpr.models import Document, Page, TableRecord
from dpr.normalize.chainage import CH_PATTERN

log = get_logger(__name__)
MAX_HEADER_ROWS = 5
CAPTION_MAX = 160
FALLBACK_MIN_CHAINAGES = 3
_NUM_CELL = re.compile(r"^-?[\d,]+(?:\.\d+)?$")
_TABLE_REF = re.compile(r"Table\s+\d+[-.]\d+[^\n]{0,100}", re.IGNORECASE)


def wants_tables(doc: Document, page: Page) -> bool:
    """Skip drawings, huge docs and image-only pages."""
    if page.char_count < OCR_MIN_CHARS or doc.n_pages > TABLE_PAGE_CAP:
        return False
    if doc.n_pages and doc.size_bytes / doc.n_pages > TABLE_MAX_BYTES_PER_PAGE and page.source.value != "ocr":   # scans are big on purpose
        return False
    return not any(s in doc.category for s in TABLE_DOC_CATEGORIES_SKIP)


def _clean(c: object) -> str:
    return re.sub(r"\s+", " ", str(c)).strip() if c is not None else ""


def _is_data_row(row: list[str]) -> bool:
    if any(CH_PATTERN.search(c) for c in row):
        return True
    return sum(bool(_NUM_CELL.match(c)) for c in row if c) >= 2


def merge_wrapped_rows(rows: list[list[str]]) -> list[list[str]]:
    """Rows with empty first cell and no chainage are wrapped continuations of the previous row."""
    out: list[list[str]] = []
    for r in rows:
        wrapped = out and not r[0] and not any(CH_PATTERN.search(c) for c in r) and any(r)
        if wrapped:
            out[-1] = [(a + " " + b).strip() for a, b in zip(out[-1], r)]
        elif any(r):
            out.append(r)
    return out


def _split_header(rows: list[list[str]]) -> tuple[list[str], list[list[str]]]:
    n = 0
    while n < min(MAX_HEADER_ROWS, len(rows)) and not _is_data_row(rows[n]):
        n += 1
    width = len(rows[0]) if rows else 0
    header = [" ".join(dict.fromkeys(rows[i][j] for i in range(n) if rows[i][j])) for j in range(width)]
    return header if n else [], rows[n:]


def nearest_caption(page: pymupdf.Page, table_top: float) -> str | None:
    """Closest text block above the table (prefers a 'Table n-m' reference)."""
    blocks = [b for b in page.get_text("blocks") if b[3] <= table_top + 1 and b[4].strip()]
    for b in reversed(blocks[-3:]):
        m = _TABLE_REF.search(b[4])
        if m:
            return _clean(m.group(0))[:CAPTION_MAX]
    return _clean(blocks[-1][4])[:CAPTION_MAX] if blocks else None


def _layout_split(words: list[tuple[float, float, float, float, str]]) -> list[list[str]]:
    """Group words into rows by y and split into cells on gaps wider than COL_GAP_PT."""
    rows: list[list[tuple]] = []
    for w in sorted(words, key=lambda w: (round(w[1] / ROW_Y_TOL), w[0])):
        if rows and abs(rows[-1][0][1] - w[1]) <= ROW_Y_TOL:
            rows[-1].append(w)
        else:
            rows.append([w])
    out = []
    for r in rows:
        cells, cur, last = [], [], None
        for w in sorted(r, key=lambda w: w[0]):
            if last is not None and w[0] - last > COL_GAP_PT:
                cells.append(" ".join(cur))
                cur = []
            cur.append(w[4])
            last = w[2]
        cells.append(" ".join(cur))
        out.append(cells)
    return out


def _record(doc: Document, page_no: int, idx: int, rows: list[list[str]], caption: str | None,
            bbox: tuple | None) -> TableRecord | None:
    rows = merge_wrapped_rows([[_clean(c) for c in r] for r in rows if r])
    if len(rows) < 2:
        return None
    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]
    header, body = _split_header(rows)
    if not body:
        return None
    tid = hashlib.sha1(f"{doc.doc_id}:{page_no}:{idx}".encode()).hexdigest()[:12]
    return TableRecord(table_id=tid, doc_id=doc.doc_id, page_no=page_no, caption=caption, header=header,
                       rows=body, bbox=tuple(round(x, 1) for x in bbox) if bbox else None)


def _find_tables_pymupdf(page: pymupdf.Page, doc: Document, page_no: int) -> list[TableRecord]:
    out = []
    for i, tb in enumerate(page.find_tables().tables):
        rec = _record(doc, page_no, i, tb.extract(), nearest_caption(page, tb.bbox[1]), tb.bbox)
        if rec:
            out.append(rec)
    return out


def extract_tables(doc: Document, page: Page) -> list[TableRecord]:
    """Tables of one PDF page; never raises (logs and returns [])."""
    try:
        pdf = pymupdf.open(doc.path)
        try:
            pg = pdf.load_page(page.page_no - 1)
            found = _find_tables_pymupdf(pg, doc, page.page_no)
            if not found and page.source.value == "ocr":          # scanned page: no text layer for ruling-line or layout detection
                from dpr.ingest.docling_tables import docling_tables
                return docling_tables(doc, page.page_no, force=True)
            if found or len(CH_PATTERN.findall(page.text)) < FALLBACK_MIN_CHAINAGES:
                return found
            words = [(w[0], w[1], w[2], w[3], w[4]) for w in pg.get_text("words")]
            rec = _record(doc, page.page_no, 99, _layout_split(words), nearest_caption(pg, 1e9), None)
            if rec:
                return [rec]
            from dpr.ingest.docling_tables import docling_tables
            return docling_tables(doc, page.page_no)
        finally:
            pdf.close()
    except (RuntimeError, ValueError, pymupdf.FileDataError) as e:
        log.warning("tables failed %s p%d: %s", doc.name, page.page_no, e)
        return []
