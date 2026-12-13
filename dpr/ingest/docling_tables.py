"""Optional third-tier table reader (IBM Docling TableFormer) for pages where ruling-line and layout detection find nothing.

Enable with DPR_DOCLING=1. Docling converts the whole PDF once (cached per path), so use it for short schedule PDFs.
"""
from __future__ import annotations

import os
from functools import lru_cache

from dpr.ingest.table_extractor import _record
from dpr.log import get_logger
from dpr.models import Document, TableRecord

log = get_logger(__name__)


def enabled() -> bool:
    """True when the user opted in via the environment."""
    return os.getenv("DPR_DOCLING") == "1"


@lru_cache(maxsize=4)
def _convert(path: str):  # noqa: ANN202
    from docling.document_converter import DocumentConverter
    return DocumentConverter().convert(path)


def docling_tables(doc: Document, page_no: int, force: bool = False) -> list[TableRecord]:
    """Tables Docling finds on one page; [] when disabled (``force`` overrides, used for scanned pages), missing or on error."""
    if not (force or enabled()):
        return []
    try:
        res = _convert(doc.path)
        out = []
        for i, t in enumerate(res.document.tables):
            if not any(p.page_no == page_no for p in t.prov):
                continue
            df = t.export_to_dataframe(res.document)
            rows = [list(map(str, df.columns))] + df.astype(str).values.tolist()
            rec = _record(doc, page_no, 200 + i, rows, None, None)
            if rec:
                out.append(rec)
        return out
    except Exception as e:  # noqa: BLE001 - optional layer must never break ingest
        log.warning("docling failed on %s p%d: %s", doc.name, page_no, e)
        return []


