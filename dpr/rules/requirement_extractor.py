"""Learn requirements from normative text: two independent passes, deterministic agreement."""
from __future__ import annotations

import hashlib
import re

from pydantic import BaseModel

from config.settings import NORMATIVE_MIN_HITS, PAGE_CHAR_CAP, PAGES_PER_BATCH_GEMINI, REL_TOL_AGREE
from dpr.db.store import Store
from dpr.extract.llm_facts import batch_pages
from dpr.findings.grounding import norm_ws, quote_in_text
from dpr.log import get_logger
from dpr.models import Document, DocType, Operator, Page, Requirement, RuleStatus
from dpr.normalize.chainage import parse_chainage
from dpr.resolve.entity_resolver import normalise_label

log = get_logger(__name__)
SHORT_DOC_PAGES = 3
SHORT_DOC_MIN_HITS = 2
_MODAL = re.compile(r"\b(shall|minimum|maximum|not less than|not more than|at least)\b", re.IGNORECASE)
OP_FAMILY = {">=": ">=", "<=": "<=", "==": "==", "between": "between", "one_of": "==", "present": "present",
             "within_chainage": "within_chainage"}


class _A(BaseModel):
    clause_ref: str | None = None
    clause_text: str
    subject: str
    parameter: str
    operator: str
    value: float | str | None = None
    value_max: float | None = None
    unit: str | None = None
    conditions: dict = {}
    ch_from: str | None = None
    ch_to: str | None = None
    page_no: int


class _As(BaseModel):
    requirements: list[_A]


class _B(BaseModel):
    parameter: str
    governing_value: float | str
    operator: str
    unit: str | None = None
    applies_to: str = ""
    applicable_stretch: str | None = None
    clause_ref: str | None = None
    verbatim_support: str
    page_no: int


class _Bs(BaseModel):
    parameters: list[_B]


def normative_docs(store: Store) -> list[tuple[Document, list[Page]]]:
    """PDF documents with pages dense in normative modal verbs."""
    out = []
    for d in store.documents():
        if d.doc_type is not DocType.PDF:
            continue
        pages = [p for p in store.pages(d.doc_id) if len(_MODAL.findall(p.text)) >= 2]
        hits = sum(len(_MODAL.findall(p.text)) for p in pages)
        short_rulebook = hits >= SHORT_DOC_MIN_HITS and d.n_pages <= SHORT_DOC_PAGES    # a one-page schedule has few sentences
        if (hits >= NORMATIVE_MIN_HITS or short_rulebook) and d.n_pages <= 80:
            out.append((d, pages))
    return out


def _num(v) -> float | None:  # noqa: ANN001
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _near(a, b) -> bool:  # noqa: ANN001
    x, y = _num(a), _num(b)
    if x is None or y is None:
        return str(a).strip().lower() == str(b).strip().lower()
    return abs(x - y) <= REL_TOL_AGREE * max(abs(x), abs(y), 1.0)


def _value(item: dict):  # noqa: ANN202
    """Pass A uses ``value``, pass B uses ``governing_value``."""
    v = item.get("value")
    return item.get("governing_value") if v is None else v


def _tokens(item: dict, widen: bool = False) -> set[str]:
    """Parameter tokens; ``widen`` adds subject / applies_to tokens."""
    toks = set(normalise_label(item["parameter"]).split("."))
    if widen:
        toks |= set(normalise_label(item.get("subject") or item.get("applies_to") or "").split("."))
    toks.discard("")
    return toks


def _similar(x: dict, y: dict) -> bool:
    for widen in (False, True):  # strict parameter overlap first, then fall back on subject / applies_to
        px, py = _tokens(x, widen), _tokens(y, widen)
        if px & py and len(px & py) / len(px | py) >= 0.5:
            return True
    return False


def agree(a: list[dict], b: list[dict]) -> list[tuple[dict, dict | None, bool]]:
    """Match pass A items to pass B items by (parameter tokens, value, operator family).

    Returns:
        (a_item, matching b_item or None, agreed) for every A item; unmatched B items follow with a_item = B-as-A.
    """
    used, out = set(), []
    for x in a:
        hit = None
        for i, y in enumerate(b):
            if i not in used and _similar(x, y) and _near(_value(x), _value(y)) \
                    and OP_FAMILY.get(x["operator"]) == OP_FAMILY.get(y["operator"]):
                hit = i
                break
        if hit is not None:
            used.add(hit)
        out.append((x, b[hit] if hit is not None else None, hit is not None))
    for i, y in enumerate(b):
        if i not in used:
            out.append((y, None, False))
    return out


def clause_is_sane(text: str, parameter: str, subject: str, value) -> bool:  # noqa: ANN001
    """Independent third check: the rule's number is written in its own clause and the clause names the parameter or subject."""
    v = _num(value) if value is not None else None
    nums = [float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*\.?\d*", text)]
    if v is not None and not any(abs(n - v) <= 1e-9 * max(1, abs(v)) for n in nums):
        return False
    words = set(normalise_label(text).split("."))
    return bool((set(normalise_label(parameter).split(".")) | set(normalise_label(subject).split("."))) & words - {""})


def _to_req(doc: Document, page: Page | None, item: dict, status: RuleStatus, pass_b: dict | None) -> Requirement | None:
    text = item.get("clause_text") or item.get("verbatim_support") or ""
    if not page or not quote_in_text(text, page.text):
        return None
    try:
        op = Operator(item["operator"])
    except ValueError:
        return None
    val = item.get("value", item.get("governing_value"))
    if status is RuleStatus.VERIFIED and not clause_is_sane(text, item.get("parameter", ""), item.get("subject") or "", val):
        status = RuleStatus.UNVERIFIED          # the two passes agreed, but the clause does not contain the claimed value
    h = hashlib.sha256(norm_ws(text).encode()).hexdigest()[:16]
    chf, cht = (parse_chainage(item["ch_from"]) if item.get("ch_from") else None,
                parse_chainage(item["ch_to"]) if item.get("ch_to") else None)
    return Requirement(req_id=f"R-{h}-{normalise_label(item['parameter'])[:20]}", clause_hash=h, source_doc_id=doc.doc_id,
                       page_no=page.page_no, clause_ref=item.get("clause_ref"), clause_text=text[:600],
                       code_name=doc.title, subject=item.get("subject") or item.get("applies_to", ""),
                       parameter=item["parameter"], operator=op, value=val, value_max=item.get("value_max"),
                       unit=item.get("unit"), conditions=item.get("conditions") or {},
                       ch_from_m=chf.metres if chf else None, ch_to_m=cht.metres if cht else None,
                       status=status, pass_a=item, pass_b=pass_b)


def extract_requirements(store: Store, client) -> int:  # noqa: ANN001
    """Run both passes over normative documents and store the requirements.

    Clauses whose hash already exists as approved/rejected are reused, not re-derived.

    Returns:
        Number of requirements stored.
    """
    from dpr.llm.prompts import REQ_A, REQ_B, req_prompt
    known = {r.clause_hash for r in store.requirements({RuleStatus.APPROVED, RuleStatus.REJECTED})}
    n = 0
    for doc, pages in normative_docs(store):
        cap = getattr(client, "page_char_cap", PAGE_CHAR_CAP)
        for batch in batch_pages(pages, getattr(client, "pages_per_batch", PAGES_PER_BATCH_GEMINI), cap):
            pg = [(p.page_no, p.text[:cap]) for p in batch]
            a = [x.model_dump() for x in client.complete_json("req_A", req_prompt(REQ_A, pg), _As).requirements]
            b = [x.model_dump() for x in client.complete_json("req_B", req_prompt(REQ_B, pg[::-1]), _Bs).parameters]
            by_no = {p.page_no: p for p in batch}
            for item, match, ok in agree(a, b):
                req = _to_req(doc, by_no.get(item.get("page_no")), item,
                              RuleStatus.VERIFIED if ok else RuleStatus.UNVERIFIED, match)
                if req and req.clause_hash not in known:
                    store.upsert_requirement(req)
                    n += 1
    log.info("requirements stored: %d", n)
    return n
