"""XDOC-COUNT (fact based): the same structure type counted differently in different documents, wherever it is written."""
from __future__ import annotations

import re
from collections import defaultdict

from dpr.db.store import Store
from dpr.models import Category, Fact, RawIssue
from dpr.validate._util import fact_evidence
from dpr.validate.structure_counts import _kind

COUNT_ATTRS = ("count", "value")
COUNT_UNITS = {"", "no", "nos", "number", "numbers", "each"}   # units that only mean 'how many'
MAX_COUNT = 1000
MAX_EVIDENCE_FACTS = 4
_DECIMAL = re.compile(r"\d+\.\d+")   # a row with decimals is a dimension row (clearance, width), not a count
_QUALIFIED = re.compile(r"existing|proposed|current|old|new|total|\bkm\b|\bm\b|length|width|each|per ", re.IGNORECASE)


def _plain(f: Fact) -> bool:
    """No real unit; and the quote must hold a single number (more means a multi-column row)."""
    if (f.unit or "").strip(". ").lower() not in COUNT_UNITS:
        return False
    return len(re.findall(r"\d+", f.quote)) <= 1


def _count_facts(store: Store) -> dict[str, list[Fact]]:
    """Plain integer counts per structure type; rows that mention existing/proposed/total etc. are skipped."""
    by_kind: dict[str, list[Fact]] = defaultdict(list)
    for f in store.facts():
        if f.attribute not in COUNT_ATTRS or f.value_num is None or not float(f.value_num).is_integer():
            continue
        k = _kind(f.subject)
        if k and 0 < f.value_num < MAX_COUNT and not _QUALIFIED.search(f.quote) and not _DECIMAL.search(f.quote) and _plain(f):
            by_kind[k].append(f)
    return by_kind


def check_count_facts(store: Store) -> list[RawIssue]:
    """Flag structure types counted with different numbers in different documents.

    Args:
        store: populated store (LLM / prose count facts improve recall).

    Returns:
        One issue per structure type with conflicting counts.
    """
    out = []
    for kind, facts in sorted(_count_facts(store).items()):
        by_val: dict[float, list[Fact]] = defaultdict(list)
        for f in facts:
            by_val[f.value_num].append(f)
        docs = {f.doc_id for f in facts}
        if len(by_val) < 2 or len(docs) < 2:
            continue
        vals = sorted(by_val)
        ev = [fact_evidence(store, fs[0]) for _, fs in sorted(by_val.items())][:MAX_EVIDENCE_FACTS]
        out.append(RawIssue(
            check_id="XDOC-COUNT", category=Category.CONSISTENCY,
            summary=f"{kind} count differs between documents: " + " vs ".join(f"{v:g}" for v in vals),
            evidence=ev, expected=f"{vals[0]:g}", observed=f"{vals[-1]:g}", delta=f"{vals[-1] - vals[0]:+g}",
            magnitude=abs(vals[-1] - vals[0]) / max(vals[0], 1),
            action_hint="Reconcile the structure count across the DPR text, schedules and tables."))
    return out
