"""LLM fact extraction over numeric-dense pages, every fact quote re-verified."""
from __future__ import annotations

import hashlib
import re

from pydantic import BaseModel

from config.settings import MIN_NUMBERS_PER_PAGE, PAGE_CHAR_CAP, PAGES_PER_BATCH_GEMINI, TABLE_DOC_CATEGORIES_SKIP
from dpr.db.store import Store
from dpr.findings.grounding import quote_in_text
from dpr.log import get_logger
from dpr.models import Document, DocType, Extractor, Fact, Page
from dpr.normalize.chainage import parse_chainage
from dpr.normalize.units import parse_quantity

log = get_logger(__name__)
_NUM = re.compile(r"\d+(?:\.\d+)?")
MAX_PAGES_PER_DOC = 60


class _LF(BaseModel):
    page_no: int
    subject: str
    attribute: str
    value_raw: str
    unit: str | None = None
    ch_from: str | None = None
    ch_to: str | None = None
    quote: str


class _LFs(BaseModel):
    facts: list[_LF]


def select_pages(store: Store, doc: Document) -> list[Page]:
    """Pages with at least MIN_NUMBERS_PER_PAGE numbers (capped per document)."""
    if doc.doc_type is DocType.XLSX or any(s in doc.category for s in TABLE_DOC_CATEGORIES_SKIP):
        return []
    pages = [p for p in store.pages(doc.doc_id) if len(_NUM.findall(p.text)) >= MIN_NUMBERS_PER_PAGE]
    return pages[:MAX_PAGES_PER_DOC]


def batch_pages(pages: list[Page], max_pages: int = PAGES_PER_BATCH_GEMINI, char_cap: int = PAGE_CHAR_CAP) -> list[list[Page]]:
    """Group pages into batches of at most ``max_pages``."""
    return [pages[i:i + max_pages] for i in range(0, len(pages), max_pages)]


def _to_fact(doc: Document, page: Page, f: _LF) -> Fact | None:
    if not quote_in_text(f.quote, page.text) or not quote_in_text(f.value_raw, f.quote, min_len=1):
        return None
    q = parse_quantity(f.value_raw)
    fid = hashlib.sha1(f"llm{doc.doc_id}{page.page_no}{f.quote}{f.attribute}".encode()).hexdigest()[:12]
    return Fact(fact_id=fid, doc_id=doc.doc_id, page_no=page.page_no, subject=f.subject, attribute=f.attribute,
                value_raw=f.value_raw, value_num=q[0] if q else None, unit=f.unit or (q[1] if q else None),
                ch_from=parse_chainage(f.ch_from) if f.ch_from else None,
                ch_to=parse_chainage(f.ch_to) if f.ch_to else None, quote=f.quote[:300],
                extractor=Extractor.LLM, confidence=0.8)


def extract_facts_llm(store: Store, client, doc: Document) -> tuple[int, int]:  # noqa: ANN001
    """Returns (kept, dropped-for-ungrounded-quote)."""
    kept = dropped = 0
    cap = getattr(client, "page_char_cap", PAGE_CHAR_CAP)
    for batch in batch_pages(select_pages(store, doc), getattr(client, "pages_per_batch", PAGES_PER_BATCH_GEMINI), cap):
        for sub in _try_batch(client, doc, batch, cap):
            by_no = {p.page_no: p for p in sub[0]}
            facts = [_to_fact(doc, by_no[f.page_no], f) for f in sub[1].facts if f.page_no in by_no]
            good = [f for f in facts if f]
            dropped += len(facts) - len(good) + sum(f.page_no not in by_no for f in sub[1].facts)
            kept += store.add_facts(good)
    return kept, dropped


def _try_batch(client, doc: Document, batch: list[Page], cap: int) -> list[tuple[list[Page], _LFs]]:  # noqa: ANN001
    """Whole batch first; if it fails and has several pages, retry one page at a time."""
    from dpr.llm.client import LLMError
    from dpr.llm.prompts import extract_facts_prompt
    try:
        prompt = extract_facts_prompt(doc.title or doc.name, [(p.page_no, p.text[:cap]) for p in batch])
        return [(batch, client.complete_json("extract_facts", prompt, _LFs))]
    except LLMError as e:
        if len(batch) == 1:
            log.warning("page %d of %s skipped: %s", batch[0].page_no, doc.name, e)
            return []
        log.warning("batch of %d pages failed for %s (%s); retrying page by page", len(batch), doc.name, e)
        return [r for p in batch for r in _try_batch(client, doc, [p], cap)]


def extract_all_llm(store: Store, client) -> None:  # noqa: ANN001
    """LLM facts for every document; failures on one doc do not stop the others."""
    store.clear_facts("llm")
    for doc in store.documents():
        try:
            kept, dropped = extract_facts_llm(store, client, doc)
            log.info("llm facts %s: kept %d dropped %d (quote verification)", doc.name, kept, dropped)
        except Exception as e:  # noqa: BLE001 - continue with the next document
            log.warning("llm facts failed for %s: %s", doc.name, e)
