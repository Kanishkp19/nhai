"""PPTX slides -> Page (title + all shape text + table cells)."""
from __future__ import annotations

from pptx import Presentation
from pptx.util import Emu

from dpr.models import Document, Page, TextSource


def _shape_texts(shape) -> list[str]:  # noqa: ANN001 - python-pptx shape types vary
    out: list[str] = []
    if shape.shape_type == 6:  # group
        for s in shape.shapes:
            out += _shape_texts(s)
    if getattr(shape, "has_text_frame", False) and shape.has_text_frame:
        t = shape.text_frame.text.strip()
        if t:
            out.append(t)
    if getattr(shape, "has_table", False) and shape.has_table:
        for row in shape.table.rows:
            out.append(" | ".join(c.text.strip() for c in row.cells))
    return out


def read_slides(doc: Document) -> list[Page]:
    """One Page per slide in reading order (top, then left).

    Args:
        doc: PPTX document.

    Returns:
        Slides as pages, 1-based.
    """
    prs = Presentation(doc.path)
    pages = []
    for i, slide in enumerate(prs.slides, 1):
        shapes = sorted(slide.shapes, key=lambda s: (s.top or Emu(0), s.left or Emu(0)))
        text = "\n".join(t for s in shapes for t in _shape_texts(s))
        imgs = any(s.shape_type == 13 for s in slide.shapes)
        pages.append(Page(doc_id=doc.doc_id, page_no=i, text=text, source=TextSource.SLIDE,
                          char_count=len(text.strip()), has_images=imgs))
    return pages
