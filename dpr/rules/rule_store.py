"""Officer decisions on learned requirements, and reuse across projects."""
from __future__ import annotations

from dpr.db.store import Store
from dpr.models import Requirement, RuleStatus


def approve(store: Store, req_id: str, reviewer: str, note: str | None = None) -> None:
    """Approve a rule (it then counts for Critical/Major findings)."""
    store.set_requirement_status(req_id, RuleStatus.APPROVED, reviewer, note)


def reject(store: Store, req_id: str, reviewer: str, note: str | None = None) -> None:
    """Reject a rule (never applied again)."""
    store.set_requirement_status(req_id, RuleStatus.REJECTED, reviewer, note)


def edit_value(store: Store, req_id: str, value: float | str, unit: str | None, reviewer: str) -> None:
    """Change a rule's value; the old value is kept in the note; the rule becomes approved.

    Raises:
        KeyError: unknown req_id.
    """
    req = next((r for r in store.requirements() if r.req_id == req_id), None)
    if req is None:
        raise KeyError(req_id)
    req.note = f"value edited from {req.value} {req.unit or ''}".strip()
    req.value, req.unit = value, unit
    store.upsert_requirement(req)
    store.set_requirement_status(req_id, RuleStatus.APPROVED, reviewer, req.note)


def reusable(store: Store, clause_hash: str) -> Requirement | None:
    """An approved requirement with the same clause hash, if any."""
    return next((r for r in store.requirements({RuleStatus.APPROVED}) if r.clause_hash == clause_hash), None)


_STATUS_ORDER = {RuleStatus.VERIFIED: 0, RuleStatus.UNVERIFIED: 1, RuleStatus.APPROVED: 2, RuleStatus.REJECTED: 3}


def dedupe(reqs: list[Requirement]) -> list[tuple[Requirement, list[str]]]:
    """Collapse rules with the same (canonical_key, operator, value, unit); verified first.

    Returns:
        (representative, [req_id of every duplicate incl. itself]); the representative is the best-status copy.
    """
    groups: dict[tuple, list[Requirement]] = {}
    for r in reqs:
        groups.setdefault((r.canonical_key or r.parameter, r.operator, r.value, r.unit), []).append(r)
    out = [(min(g, key=lambda r: _STATUS_ORDER[r.status]), [r.req_id for r in g]) for g in groups.values()]
    return sorted(out, key=lambda t: (_STATUS_ORDER[t[0].status], t[0].parameter))
