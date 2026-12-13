"""Discover files and ingest them into the store."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path

from config.settings import HASH_CHUNK
from dpr.db.store import Store
from dpr.log import get_logger
from dpr.models import Document, DocType, Page, TextSource

log = get_logger(__name__)
EXT = {".pdf": DocType.PDF, ".xlsx": DocType.XLSX, ".pptx": DocType.PPTX, ".kmz": DocType.KML,
       ".kml": DocType.KML}
SKIP_DIRS = {"_uploads_tmp"}


@dataclass
class IngestStats:
    ingested: int = 0
    skipped: int = 0
    failed: list[str] = field(default_factory=list)
    pages: int = 0


def sha16(path: Path) -> str:
    """Streamed sha256 truncated to 16 hex chars."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(HASH_CHUNK):
            h.update(chunk)
    return h.hexdigest()[:16]


def discover(root: Path) -> list[Document]:
    """Find supported files under root (skips zips, dotfiles, ~$ temp files)."""
    docs = []
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.name.startswith((".", "~$")) or p.suffix.lower() not in EXT:
            continue
        rel = p.relative_to(root).parts
        category = p.parent.name if len(rel) > 1 else "root"
        docs.append(Document(doc_id=sha16(p), path=str(p), name=p.name, doc_type=EXT[p.suffix.lower()],
                             size_bytes=p.stat().st_size, category=category, title=p.stem))
    return docs


def _add_table_text(page: Page, tables: list) -> None:  # noqa: ANN001
    """Scanned page: append the table as read from the image so its row quotes can be verified against the page text."""
    if not tables:
        return
    rows = [" ".join(r) for t in tables for r in [t.header, *t.rows]]
    page.text += "\n[table read from the scanned image]\n" + "\n".join(rows)
    page.char_count = len(page.text.strip())


def _ingest_one(store: Store, doc: Document, stats: IngestStats) -> None:
    from dpr.ingest import kml_reader, pdf_reader, pptx_reader, table_extractor, xlsx_reader
    if doc.doc_type is DocType.PDF:
        pages = list(pdf_reader.iter_pages(doc))
        doc.n_pages = len(pages)
        store.upsert_document(doc)
        tables = []
        for pg in pages:
            if table_extractor.wants_tables(doc, pg):
                found = table_extractor.extract_tables(doc, pg)
                tables += found
                if pg.source is TextSource.OCR:
                    _add_table_text(pg, found)
        stats.pages += store.add_pages(pages)
        store.add_tables(tables)
    elif doc.doc_type is DocType.XLSX:
        pages, tables, facts = xlsx_reader.read_workbook(doc)
        doc.n_pages = len(pages)
        store.upsert_document(doc)
        stats.pages += store.add_pages(pages)
        store.add_tables(tables)
        store.add_facts(facts)
    elif doc.doc_type is DocType.PPTX:
        pages = pptx_reader.read_slides(doc)
        doc.n_pages = len(pages)
        store.upsert_document(doc)
        stats.pages += store.add_pages(pages)
    else:
        pts = kml_reader.read_kml(doc)
        doc.n_pages = 1
        store.upsert_document(doc)
        store.add_alignment_points(doc.doc_id, pts)
        names = "\n".join(p.chainage.raw for p in pts)
        head = (f"alignment placemarks {pts[0].chainage.raw} … {pts[-1].chainage.raw} ({len(pts)} points)"
                if pts else "alignment placemarks (none)")
        text = head + "\n" + names
        store.add_pages([Page(doc_id=doc.doc_id, page_no=1, text=text, source=TextSource.CELL,
                              char_count=len(text))])


def ingest_all(store: Store, root: Path, *, force: bool = False) -> IngestStats:
    """Ingest every supported file; skip docs already stored unless ``force``.

    Failures are recorded in stats, never raised, so one bad file cannot stop a run.
    """
    stats = IngestStats()
    for doc in discover(root):
        if not force and store.has_document(doc.doc_id):
            stats.skipped += 1
            continue
        try:
            _ingest_one(store, doc, stats)
            stats.ingested += 1
            log.info("ingested %s (%d pages)", doc.name, doc.n_pages)
        except Exception as e:  # noqa: BLE001 - boundary: any parser error must not abort the run
            log.error("ingest failed %s: %s", doc.name, e)
            stats.failed.append(f"{doc.name}: {e}")
    return stats
