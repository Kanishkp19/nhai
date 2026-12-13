"""Policy-based severity assignment."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from dpr.models import RawIssue, Requirement, RuleStatus, Severity

ORDER = [Severity.ADVISORY, Severity.MINOR, Severity.MAJOR, Severity.CRITICAL]
REL_ESCALATE = 0.05
INR_ESCALATE = 1e7


@dataclass
class Policy:
    default: dict[str, str]
    fallback: str
    first_page_critical: tuple[str, ...] = ()
    non_first: str = "Major"


def load_policy(path: Path) -> Policy:
    """Load the severity policy JSON.

    Raises:
        FileNotFoundError / json.JSONDecodeError on a missing or broken file.
    """
    d = json.loads(Path(path).read_text())
    return Policy(default=d["default"], fallback=d.get("fallback", "Minor"),
                  first_page_critical=tuple(d.get("first_page_critical", ())),
                  non_first=d.get("non_first_page_severity", "Major"))


def _bump(sev: Severity, to: Severity) -> Severity:
    return max(sev, to, key=ORDER.index)


def assign(issue: RawIssue, req: Requirement | None, policy: Policy) -> Severity:
    """Severity = policy default, escalated by magnitude, capped for unapproved rules.

    Args:
        issue: raw issue.
        req: the requirement it was derived from, if any.
        policy: loaded policy.

    Returns:
        Severity.
    """
    sev = Severity(policy.default.get(issue.check_id, policy.fallback))
    if issue.check_id in policy.first_page_critical and not issue.magnitude:
        sev = Severity(policy.non_first)
    if issue.check_id.startswith(("ARITH", "CONT")) and issue.magnitude:
        rel = issue.magnitude
        if issue.check_id == "ARITH-SUM" and rel >= INR_ESCALATE:
            sev = _bump(sev, Severity.CRITICAL)
    if req is not None and req.status in (RuleStatus.VERIFIED, RuleStatus.UNVERIFIED):
        sev = Severity.ADVISORY
    return sev
