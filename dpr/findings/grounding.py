"""Quote verification: every Evidence quote must be found again in stored text."""
from __future__ import annotations

import re

from config.settings import QUOTE_MIN_LEN
from dpr.db.store import Store
from dpr.log import get_logger
from dpr.models import Evidence, RawIssue

log = get_logger(__name__)
_DASH = str.maketrans({"–": "-", "—": "-", "‐": "-", "‑": "-", "−": "-", "’": "'", "‘": "'", "“": '"', "”": '"'})
_STRIP = re.compile(r"[\s|]+")


def norm_ws(s: str) -> str:
    """Case-fold, unify dashes/quotes, drop all whitespace and table pipes."""
    return _STRIP.sub("", s.translate(_DASH).lower())


def quote_in_text(quote: str, text: str, min_len: int = QUOTE_MIN_LEN) -> bool:
    """True if ``quote`` occurs in ``text`` after normalisation and is at least ``min_len`` long."""
    q = norm_ws(quote)
    return len(q) >= min(min_len, max(1, len(q))) and bool(q) and q in norm_ws(text)


def verify_evidence(store: Store, ev: Evidence) -> Evidence:
    """Return ``ev`` with quote_verified set from the stored page/cell text."""
    page = store.get_page(ev.doc_id, ev.page_no)
    ok = bool(page) and quote_in_text(ev.quote, page.text)
    if page and not ok and ev.table_ref:  # table-row quote: cell order in the text layer may differ
        toks = [tok for tok in ev.quote.split() if norm_ws(tok)]   # separators like '|' normalise to empty
        ok = bool(toks) and all(quote_in_text(tok, page.text, min_len=1) for tok in toks)
    return ev.model_copy(update={"quote_verified": ok})


def filter_grounded(store: Store, issues: list[RawIssue]) -> tuple[list[RawIssue], int]:
    """Drop evidence whose quote cannot be re-found; drop issues left with none.

    Returns:
        (grounded issues, number of dropped evidence items).
    """
    out, dropped = [], 0
    for iss in issues:
        ev = [verify_evidence(store, e) for e in iss.evidence]
        good = [e for e in ev if e.quote_verified]
        dropped += len(ev) - len(good)
        for e in ev:
            if not e.quote_verified:
                log.warning("ungrounded quote dropped [%s] %s p%d: %r", iss.check_id, e.doc_name, e.page_no, e.quote[:80])
        if good:
            out.append(iss.model_copy(update={"evidence": good}))
    return out, dropped
