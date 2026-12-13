"""Tesseract OCR wrapper."""
from __future__ import annotations

import io
import shutil
from pathlib import Path

import pymupdf

from config.settings import OCR_DPI


class OCRUnavailable(RuntimeError):
    """Raised when tesseract or pytesseract is missing."""


def tesseract_available() -> bool:
    """True if the tesseract binary and pytesseract are usable."""
    try:
        import pytesseract  # noqa: F401
    except ImportError:
        return False
    return shutil.which("tesseract") is not None


def ocr_page(path: Path, page_no: int, dpi: int = OCR_DPI) -> str:
    """OCR one PDF page.

    Raises:
        OCRUnavailable: tesseract missing.
    """
    if not tesseract_available():
        raise OCRUnavailable("tesseract not installed")
    import pytesseract
    from PIL import Image
    pdf = pymupdf.open(path)
    try:
        png = pdf.load_page(page_no - 1).get_pixmap(dpi=dpi).tobytes("png")
    finally:
        pdf.close()
    return pytesseract.image_to_string(Image.open(io.BytesIO(png)))
