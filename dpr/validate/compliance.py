"""Apply learned requirements to facts. The comparison is plain code."""
from __future__ import annotations

from config.settings import MAX_EVIDENCE
from dpr.db.store import Store
from dpr.models import Category, Evidence, Fact, Operator, RawIssue, Requirement, RuleStatus
from dpr.normalize.units import to_base
from dpr.resolve.entity_resolver import normalise_label
from dpr.validate._util import doc_names, fact_evidence

MIN_OVERLAP = 0.6
GENERIC_PARAM_TOKENS = 2   # parameters this short say nothing about WHICH element they apply to
EPS = 1e-9


def _tokens(s: str) -> set[str]:
    return set(normalise_label(s).split("."))


def candidate_facts(store: Store, req: Requirement) -> list[Fact]:
    """Facts whose subject+attribute covers the requirement parameter tokens."""
    want = _tokens(req.parameter)
    if not want:
        return []
    out = []
    for f in store.facts():
        if f.value_num is None or f.attribute in ("cell_error", "range_extent"):
            continue
        have = _tokens(f.subject + " " + f.attribute)
        if len(want & have) / len(want) >= MIN_OVERLAP and _subject_ok(req, f):
            out.append(f)
    return out


def _subject_ok(req: Requirement, f: Fact) -> bool:
    """A generic parameter ('width', 'speed') must also match the rule's subject ('service road'), else any row would match."""
    if len(_tokens(req.parameter)) > GENERIC_PARAM_TOKENS:
        return True
    subj = _tokens(req.subject) - _tokens(req.parameter)
    return not subj or bool(subj & _tokens(f.subject + " " + f.quote))


def _holds(op: Operator, v: float, req_v: float, req_max: float | None) -> bool:
    if op is Operator.GE:
        return v >= req_v - EPS
    if op is Operator.LE:
        return v <= req_v + EPS
    if op is Operator.EQ:
        return abs(v - req_v) <= EPS * max(1, abs(req_v))
    if op is Operator.RANGE and req_max is not None:
        return req_v - EPS <= v <= req_max + EPS
    return True


def _req_evidence(store: Store, req: Requirement) -> Evidence:
    return Evidence(doc_id=req.source_doc_id, doc_name=doc_names(store).get(req.source_doc_id, ""),
                    page_no=req.page_no, table_ref=req.clause_ref, quote=req.clause_text[:300],
                    value=f"{req.operator.value} {req.value} {req.unit or ''}".strip())


def _same_unit(f: Fact, req: Requirement, rv: float) -> tuple[float, float]:
    v, _ = to_base(f.value_num, f.unit)
    r, _ = to_base(rv, req.unit)
    return v, r


def check_requirements(store: Store) -> list[RawIssue]:
    """REQ-CHECK: facts violating verified/approved requirements; REQ-STRETCH: chainage applicability.

    Args:
        store: store with requirements and facts.

    Returns:
        Raw issues with two evidence items each (clause + fact).
    """
    out: list[RawIssue] = []
    for req in store.requirements({RuleStatus.VERIFIED, RuleStatus.APPROVED}):
        try:
            rv = float(req.value) if req.value is not None else None
        except (TypeError, ValueError):
            continue
        if req.operator is Operator.WITHIN_CHAINAGE:
            out += _stretch_issues(store, req, rv)
        elif rv is not None:
            out += _value_issues(store, req, rv)
    return _collapse(out)[: MAX_EVIDENCE * 20]


def _collapse(issues: list[RawIssue]) -> list[RawIssue]:
    """One issue per (rule wording, observed value): duplicate rules / repeated facts become extra evidence."""
    merged: dict[tuple, RawIssue] = {}
    for i in issues:
        key = (i.check_id, normalise_label(i.summary.split(":")[0]), i.expected, i.observed)
        first = merged.setdefault(key, i)
        if first is not i and len(first.evidence) < MAX_EVIDENCE and i.evidence[-1] not in first.evidence:
            first.evidence.append(i.evidence[-1])
    return list(merged.values())


def _value_issues(store: Store, req: Requirement, rv: float) -> list[RawIssue]:
    out = []
    for f in candidate_facts(store, req):
        if req.ch_from_m is not None and f.ch_from and not (req.ch_from_m <= f.ch_from.metres <= (req.ch_to_m or 1e12)):
            continue
        v, r = _same_unit(f, req, rv)
        if not _holds(req.operator, v, r, req.value_max):
            out.append(RawIssue(
                check_id="REQ-CHECK", category=Category.COMPLIANCE, requirement_id=req.req_id,
                summary=f"{req.parameter}: {f.value_raw} {f.unit or ''} violates the requirement ({req.operator.value} {req.value} {req.unit or ''})".replace("  ", " "),
                evidence=[_req_evidence(store, req), fact_evidence(store, f)],
                expected=f"{req.operator.value} {req.value} {req.unit or ''}".strip(), observed=f"{f.value_raw} {f.unit or ''}".strip(),
                delta=f"{v - r:+g}", magnitude=abs(v - r)))
    return out


def _stretch_issues(store: Store, req: Requirement, rv: float | None) -> list[RawIssue]:
    if req.ch_from_m is None or req.ch_to_m is None or rv is None:
        return []
    out = []
    for f in candidate_facts(store, req):
        if f.ch_from is None:
            continue
        v, r = _same_unit(f, req, rv)
        inside = req.ch_from_m <= f.ch_from.metres <= req.ch_to_m
        if abs(v - r) <= EPS and not inside:
            out.append(RawIssue(check_id="REQ-STRETCH", category=Category.COMPLIANCE, requirement_id=req.req_id,
                                summary=f"{req.parameter} = {f.value_raw} applies only within the stretches stated in the schedule, but occurs at {f.ch_from.raw}",
                                evidence=[_req_evidence(store, req), fact_evidence(store, f)],
                                expected="inside the stated stretches", observed=f.ch_from.raw))
    return out
