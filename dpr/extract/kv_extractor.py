"""Generic ``label = value unit`` extraction (drawing callouts, key-value lines)."""
from __future__ import annotations

import hashlib
import re

from dpr.models import Extractor, Fact, Page
from dpr.normalize.chainage import CH_PATTERN, parse_chainage
from dpr.normalize.units import UNIT_ALIASES, parse_number

KV_PATTERN = re.compile(
    r"^\s*(?P<label>[A-Za-zΔ][^=:\n]{1,39}?)\s*[=:]\s*(?P<num>-?\d[\d,]*(?:\.\d+)?)\s*"
    r"(?P<unit>km/h|km/hr|kmph|km|mtrs?|m|%|mm|cm|nos\.?)?\s*[.;,]?\s*$", re.IGNORECASE)
CH_LOOKBACK_LINES = 12


def _fid(doc_id: str, page_no: int, n: int) -> str:
    return hashlib.sha1(f"kv{doc_id}{page_no}{n}".encode()).hexdigest()[:12]


def extract_kv(page: Page) -> list[Fact]:
    """Facts for every ``label = number [unit]`` line of a page.

    The nearest chainage-bearing line within CH_LOOKBACK_LINES above is attached as ``ch_from``
    (so a curve callout block keeps its HIP chainage).

    Args:
        page: a text page.

    Returns:
        Facts with extractor=KV.
    """
    lines = page.text.splitlines()
    facts, last_ch, last_idx = [], None, -999
    for i, line in enumerate(lines):
        if CH_PATTERN.search(line) and not KV_PATTERN.match(line):
            last_ch, last_idx = parse_chainage(line), i
        m = KV_PATTERN.match(line)
        if not m:
            continue
        val = parse_number(m["num"])
        if val is None:
            continue
        unit = UNIT_ALIASES.get(m["unit"].lower(), m["unit"].lower()) if m["unit"] else None
        ch = last_ch if i - last_idx <= CH_LOOKBACK_LINES else None
        ctx = lines[last_idx].strip() if ch else ""
        facts.append(Fact(fact_id=_fid(page.doc_id, page.page_no, i), doc_id=page.doc_id, page_no=page.page_no,
                          sheet=page.sheet, subject=ctx[:60] or "page", attribute=m["label"].strip(),
                          value_raw=m["num"], value_num=val, unit=unit, ch_from=ch,
                          quote=line.strip()[:300], extractor=Extractor.KV))
    return facts
