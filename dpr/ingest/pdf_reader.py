"""PDF page streaming. Lazy, per-page try/except (corrupt streams exist)."""
from __future__ import annotations

import hashlib
from collections.abc import Iterator
from pathlib import Path

import pymupdf

from config.settings import SNIPPET_DIR, SNIPPET_DPI, SNIPPET_PAD_PT, OCR_MAX_PAGES_PER_DOC, OCR_MIN_CHARS
from dpr.log import get_logger
from dpr.models import Document, Page, TextSource

log = get_logger(__name__)
pymupdf.TOOLS.mupdf_display_errors(False)


def iter_pages(doc: Document) -> Iterator[Page]:
    """Yield one Page per PDF page; a failing page yields empty text and a warning.

    Args:
        doc: PDF document.

    Yields:
        Page objects, 1-based.

    Raises:
        pymupdf.FileDataError: if the file cannot be opened at all.
    """
    pdf = pymupdf.open(doc.path)
    ocr_done = 0
    try:
        for i in range(pdf.page_count):
            text, imgs = "", False
            try:
                pg = pdf.load_page(i)
                text = pg.get_text("text")
                imgs = bool(pg.get_images())
            except (RuntimeError, ValueError, pymupdf.FileDataError) as e:
                log.warning("%s page %d unreadable: %s", doc.name, i + 1, e)
            source = TextSource.NATIVE
            if len(text.strip()) < OCR_MIN_CHARS and imgs and ocr_done < OCR_MAX_PAGES_PER_DOC:
                text, source, ocr_done = _try_ocr(doc, i + 1, text, ocr_done)
            yield Page(doc_id=doc.doc_id, page_no=i + 1, text=text, source=source,
                       char_count=len(text.strip()), has_images=imgs)
    finally:
        pdf.close()


def _try_ocr(doc: Document, page_no: int, text: str, done: int) -> tuple[str, TextSource, int]:
    """OCR a scanned page (image, no text layer); keep the native text when Tesseract is missing or fails."""
    from dpr.ingest.ocr import OCRUnavailable, ocr_page
    try:
        return ocr_page(Path(doc.path), page_no), TextSource.OCR, done + 1
    except OCRUnavailable:
        return text, TextSource.NATIVE, OCR_MAX_PAGES_PER_DOC          # stop trying for this document
    except Exception as e:  # noqa: BLE001 - OCR is best effort
        log.warning("%s page %d OCR failed: %s", doc.name, page_no, e)
        return text, TextSource.NATIVE, done + 1


def needs_ocr(page: Page) -> bool:
    """True when a page has too little text to be a real text page."""
    return page.char_count < OCR_MIN_CHARS


def page_words(path: Path, page_no: int) -> list[tuple[float, float, float, float, str]]:
    """Words with bbox for one page: (x0, y0, x1, y1, text)."""
    pdf = pymupdf.open(path)
    try:
        return [(w[0], w[1], w[2], w[3], w[4]) for w in pdf.load_page(page_no - 1).get_text("words")]
    finally:
        pdf.close()


def render_snippet(doc: Document, page_no: int, quote: str | None) -> Path | None:
    """Render the page region around ``quote`` (or the whole page) to a PNG, cached.

    Returns:
        PNG path or None if the page cannot be rendered.
    """
    key = hashlib.sha1(f"{quote}".encode()).hexdigest()[:8]
    out = SNIPPET_DIR / f"{doc.doc_id}_{page_no}_{key}.png"
    if out.exists():
        return out
    try:
        pdf = pymupdf.open(doc.path)
        try:
            pg = pdf.load_page(page_no - 1)
            clip = None
            hits = pg.search_for(quote[:60]) if quote else []
            if hits:
                r = hits[0]
                clip = pymupdf.Rect(r.x0 - SNIPPET_PAD_PT * 4, r.y0 - SNIPPET_PAD_PT,
                                    r.x1 + SNIPPET_PAD_PT * 4, r.y1 + SNIPPET_PAD_PT) & pg.rect
            SNIPPET_DIR.mkdir(parents=True, exist_ok=True)
            pg.get_pixmap(dpi=SNIPPET_DPI * (2 if clip else 1), clip=clip).save(out)
        finally:
            pdf.close()
    except (RuntimeError, ValueError, OSError) as e:
        log.warning("snippet failed %s p%d: %s", doc.name, page_no, e)
        return None
    return out
