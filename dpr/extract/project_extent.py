"""Project start / end chainage and length stated in running text, whatever the wording (Google LangExtract)."""
from __future__ import annotations

import hashlib
import re

from config.settings import Settings
from dpr.db.store import Store
from dpr.extract import lx_util
from dpr.extract.identity import KEY_EXTENT, KEY_LEN
from dpr.findings.grounding import quote_in_text
from dpr.log import get_logger
from dpr.models import Extractor, Fact, Page
from dpr.normalize.chainage import CH_PATTERN, parse_chainage

log = get_logger(__name__)
MAX_PAGES = 30
_LENGTH_WORDS = re.compile(r"\b(length|long|km)\b", re.IGNORECASE)
PROMPT = ("Extract the extent of the WHOLE project highway as stated in the text: the start chainage, the end chainage and the "
          "total project length. Use the exact words for extraction_text. Attributes: 'start' and 'end' (chainages exactly as "
          "written, e.g. 8+500), 'length_km' (number in km, digits only). Ignore sub-sections, individual structures, "
          "existing roads outside the project and other highways. Skip anything that is not the whole-project extent or length.")


def _examples():  # noqa: ANN202
    import langextract as lx
    return [lx.data.ExampleData(
        text="The project upgrades NH-99 and is 12.400 km long, from km 3+100 to km 15+500. Bridge B1 is at 4+200.",
        extractions=[lx.data.Extraction(extraction_class="project_extent",
                                        extraction_text="12.400 km long, from km 3+100 to km 15+500",
                                        attributes={"start": "3+100", "end": "15+500", "length_km": "12.400"})])]


def _pages(store: Store) -> list[tuple[str, Page]]:
    out = []
    for d in store.documents():
        if d.doc_type.value == "pdf":
            out += [(d.doc_id, p) for p in store.pages(d.doc_id)
                    if len(CH_PATTERN.findall(p.text)) >= 2 and _LENGTH_WORDS.search(p.text)]
    return out[:MAX_PAGES]


def _facts(doc_id: str, page: Page, quote: str, a: dict) -> list[Fact]:
    if not quote or not quote_in_text(quote, page.text):
        return []
    mk = lambda kind, **kw: Fact(  # noqa: E731
        fact_id=hashlib.sha1(f"pe{doc_id}{page.page_no}{quote}{kind}".encode()).hexdigest()[:12], doc_id=doc_id,
        page_no=page.page_no, subject="Project", quote=quote[:300], extractor=Extractor.LLM, confidence=0.8, **kw)
    out = []
    s, e = (parse_chainage(str(a.get(k, "")), "design") for k in ("start", "end"))
    if s and e and str(a["start"]) in quote and str(a["end"]) in quote and e.metres > s.metres:
        out.append(mk("ext", attribute="project_extent", value_raw=f"{s.raw} to {e.raw}", value_num=e.metres - s.metres,
                      ch_from=s, ch_to=e, canonical_key=KEY_EXTENT))
    try:
        km = float(a["length_km"])
    except (KeyError, TypeError, ValueError):
        return out
    if str(a["length_km"]) in quote:
        out.append(mk("len", attribute="project_length", value_raw=str(a["length_km"]), value_num=km, unit="km",
                      canonical_key=KEY_LEN))
    return out


def extract_project_extent(store: Store, settings: Settings) -> int:
    """Add project extent / length facts from sentences; returns how many were stored."""
    if not lx_util.available():
        return 0
    n = 0
    for doc_id, page in _pages(store):
        for text, attrs in lx_util.run("extent", page.text, PROMPT, _examples(), settings):
            n += store.add_facts(_facts(doc_id, page, text, attrs))
    log.info("project extent facts stored: %d", n)
    return n
