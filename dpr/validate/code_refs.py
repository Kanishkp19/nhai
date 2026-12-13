"""REQ-CODE-REF: one defined term ("the Manual") bound to different code numbers in the same package."""
from __future__ import annotations

import re
from collections import defaultdict

from dpr.db.store import Store
from dpr.models import Category, Evidence, RawIssue
from dpr.validate._util import doc_names

_CITE = re.compile(r"\bIRC\s*[:\-]?\s*SP\s*[:\-]?\s*(\d{1,3})(?:\s*[-:–]\s*(\d{4}))?", re.IGNORECASE)
_DEFINES = re.compile(r"referred\s+(?:to\s+)?(?:herein\s+)?(?:below\s+)?as\s+(?:the\s+)?[\"'‘“]?manual", re.IGNORECASE)
DEFINE_WINDOW = 260          # chars after a citation in which "referred to as the Manual" must appear
QUOTE_BEFORE, QUOTE_AFTER = 120, 200
Cite = tuple[str, str, int, str]     # (code number, doc_id, page_no, quote)


def _manual_citations(store: Store) -> list[Cite]:
    """Every IRC SP citation that the text itself defines as 'the Manual'."""
    out: list[Cite] = []
    for d in store.documents():
        for p in store.pages(d.doc_id):
            for m in _CITE.finditer(p.text):
                if _DEFINES.search(p.text[m.end(): m.end() + DEFINE_WINDOW]):
                    q = " ".join(p.text[max(0, m.start() - QUOTE_BEFORE): m.end() + QUOTE_AFTER].split())
                    out.append((m.group(1), d.doc_id, p.page_no, q))
    return out


def _usage(store: Store) -> dict[str, int]:
    """How many pages cite each SP number anywhere, to show which one the package mostly uses."""
    use: dict[str, int] = defaultdict(int)
    for d in store.documents():
        for p in store.pages(d.doc_id):
            for n in {m.group(1) for m in _CITE.finditer(p.text)}:
                use[n] += 1
    return use


def check_code_refs(store: Store) -> list[RawIssue]:
    """Flag a document that binds 'the Manual' to more than one IRC SP number.

    Args:
        store: populated store.

    Returns:
        One issue per document with conflicting Manual definitions.
    """
    by_doc: dict[str, list[Cite]] = defaultdict(list)
    for c in _manual_citations(store):
        by_doc[c[1]].append(c)
    use, names, out = _usage(store), doc_names(store), []
    for doc_id, cites in by_doc.items():
        nums = sorted({c[0] for c in cites}, key=lambda n: -use.get(n, 0))
        if len(nums) < 2:
            continue
        first = {n: next(c for c in cites if c[0] == n) for n in nums}
        ev = [Evidence(doc_id=doc_id, doc_name=names.get(doc_id, doc_id), page_no=c[2], quote=c[3], value=f"IRC SP:{n}")
              for n, c in first.items()]
        out.append(RawIssue(
            check_id="REQ-CODE-REF", category=Category.COMPLIANCE,
            summary=f"{names.get(doc_id, doc_id)} defines 'the Manual' as different codes: "
                    + " vs ".join(f"IRC SP:{n}" for n in nums),
            evidence=ev, expected=f"IRC SP:{nums[0]} (cited on {use.get(nums[0], 0)} pages in the package)",
            observed=", ".join(f"IRC SP:{n} (p{first[n][2]})" for n in nums[1:]),
            action_hint="Confirm which code governs; the package uses one code number for 'the Manual'."))
    return out
