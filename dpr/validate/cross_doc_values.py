"""Same canonical key, different value at different places."""
from __future__ import annotations

import re
from collections import defaultdict

from config.settings import MAX_EVIDENCE
from dpr.db.store import Store
from dpr.models import Category, Fact, RawIssue
from dpr.validate._util import fact_evidence

ATTRS = ("value", "row_count", "count")
REL_EQ = 1e-9


MAX_COUNT = 1000
MAX_SUBJECT = 45


def _is_count(f: Fact) -> bool:
    """Integer-valued, short, digit-free label: a count of things."""
    return (f.value_num is not None and float(f.value_num).is_integer() and 0 <= f.value_num < MAX_COUNT
            and len(f.subject) <= MAX_SUBJECT and not any(ch.isdigit() for ch in f.subject))


def _anchored(facts: list[Fact]) -> bool:
    """The group contains a list-row count or a label that declares counts '(Nos)'."""
    return any(f.attribute == "row_count" or "(nos" in f.subject.lower() for f in facts)


_NUM = re.compile(r"(?<![\d.])\d+(?:\.\d+)?(?![\d.])")


def _explained(by_val: dict[float, list[Fact]]) -> set[float]:
    """Values that also appear in another value's source row (a current/proposed pair), so they are not a conflict."""
    out = set()
    for v in by_val:
        for w, fs in by_val.items():
            if w != v and any(float(n) == v for f in fs for n in _NUM.findall(f.quote)):
                out.add(v)
    return out


def _conflated_subtypes(facts: list[Fact]) -> bool:
    """One label is a strict word-subset of another ('vehicular underpass' vs 'light vehicular underpass')."""
    sets = {frozenset(f.subject.lower().replace("(nos.)", "").split()) for f in facts}
    return any(a < b for a in sets for b in sets)


def _project_ok(f: Fact, majority: str | None) -> bool:
    return f.project_tag in (None, majority)


def check_cross_doc_values(store: Store) -> list[RawIssue]:
    """XDOC-VALUE: facts with one canonical key but different numbers in different places.

    Args:
        store: store whose facts carry canonical keys (run the resolver first).

    Returns:
        One issue per conflicting key; evidence = one fact per distinct value (cross-document first).
    """
    from dpr.extract.identity import majority_identity
    ident = majority_identity(store)
    groups: dict[str, list[Fact]] = defaultdict(list)
    for a in ATTRS:
        for f in store.facts(attribute=a):
            if f.canonical_key and _is_count(f) and _project_ok(f, ident.nh if ident else None):
                groups[f.canonical_key.rsplit(".", 1)[0]].append(f)
    out = []
    for key, facts in groups.items():
        by_val: dict[float, list[Fact]] = defaultdict(list)
        for f in facts:
            by_val[round(f.value_num, 6)].append(f)
        for v in _explained(by_val):
            by_val.pop(v)
        if len(by_val) < 2 or not _anchored(facts) or _conflated_subtypes(facts):
            continue
        ev = [fact_evidence(store, fs[0], fs[0].value_raw) for _, fs in sorted(by_val.items())][:MAX_EVIDENCE]
        vals = sorted(by_val)
        out.append(RawIssue(check_id="XDOC-VALUE", category=Category.CONSISTENCY,
                            summary=f"'{facts[0].subject}' is stated with different values: "
                                    + " vs ".join(f"{v:g}" for v in vals),
                            evidence=ev, expected=f"{vals[0]:g}", observed=f"{vals[-1]:g}",
                            delta=f"{vals[-1] - vals[0]:+g}", magnitude=abs(vals[-1] - vals[0]),
                            action_hint="Reconcile the count/value across tables and documents."))
    return out
