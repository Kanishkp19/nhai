"""Structure counts written in running text ("11 minor bridges"), extracted with Google LangExtract.

LangExtract grounds every extraction to an exact span of the source text; we additionally re-verify the quote and the
number against the stored page, so unsupported values are dropped like any other LLM fact.
"""
from __future__ import annotations

import hashlib
import re

from config.settings import Settings
from dpr.db.store import Store
from dpr.extract import lx_util
from dpr.findings.grounding import quote_in_text
from dpr.log import get_logger
from dpr.models import Extractor, Fact, Page
from dpr.normalize.units import parse_quantity

log = get_logger(__name__)
_STRUCT = re.compile(r"\b(bridges?|culverts?|vups?|lvups?|svups?|flyovers?|underpass(?:es)?|overpass(?:es)?|rob|toll plazas?)\b", re.I)
MAX_PAGES = 40
PROMPT = ("Extract every statement of how MANY structures the project has (bridges, culverts, underpasses, flyovers, "
          "interchanges, toll plazas). Use the exact words from the text for extraction_text. Put the structure type in the "
          "'structure' attribute (singular, e.g. 'Minor bridge') and the number in the 'count' attribute (digits, or the number word exactly as written). "
          "Ignore chainages, lengths, widths and anything that is not a count of structures.")


def _examples():  # noqa: ANN202
    import langextract as lx
    return [lx.data.ExampleData(
        text="The project has 4 major bridges and 22 minor bridges. A culvert is provided at every 300 m.",
        extractions=[
            lx.data.Extraction(extraction_class="structure_count", extraction_text="4 major bridges",
                               attributes={"structure": "Major bridge", "count": "4"}),
            lx.data.Extraction(extraction_class="structure_count", extraction_text="22 minor bridges",
                               attributes={"structure": "Minor bridge", "count": "22"})])]


def _pages(store: Store) -> list[tuple[str, Page]]:
    out = []
    for d in store.documents():
        if d.doc_type.value != "pdf":
            continue
        out += [(d.name, p) for p in store.pages(d.doc_id) if _STRUCT.search(p.text) and re.search(r"\d", p.text)]
    return out[:MAX_PAGES]


_WORDS = dict(zip("one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen "
                  "eighteen nineteen twenty".split(), range(1, 21)))


def _fact(doc_id: str, page: Page, quote: str, structure: str, count: str) -> Fact | None:
    word = count.strip().lower()
    q = (float(_WORDS[word]), "") if word in _WORDS else parse_quantity(count)
    if q is None or not quote_in_text(quote, page.text) or count.lower() not in quote.lower():
        return None
    fid = hashlib.sha1(f"pc{doc_id}{page.page_no}{quote}".encode()).hexdigest()[:12]
    return Fact(fact_id=fid, doc_id=doc_id, page_no=page.page_no, subject=structure, attribute="count", value_raw=count,
                value_num=q[0], quote=quote[:300], extractor=Extractor.LLM, confidence=0.8)


def extract_prose_counts(store: Store, settings: Settings) -> int:
    """Add count facts found in sentences; returns the number stored. Needs a Gemini key."""
    ids = {d.name: d.doc_id for d in store.documents()}
    if not lx_util.available():
        return 0
    n = 0
    for name, page in _pages(store):
        found = lx_util.run("counts", page.text, PROMPT, _examples(), settings)
        facts = [_fact(ids[name], page, text, attrs.get("structure", ""), str(attrs.get("count", ""))) for text, attrs in found]
        n += store.add_facts([f for f in facts if f and f.subject])
    log.info("prose counts stored: %d", n)
    return n
