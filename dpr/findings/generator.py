"""RawIssue -> Finding. Template wording is fully grounded; LLM wording is number-checked."""
from __future__ import annotations

import hashlib
import re

from pydantic import BaseModel

from dpr.db.store import Store
from dpr.findings.severity import Policy, assign
from dpr.log import get_logger
from dpr.models import Finding, RawIssue, Severity, TextSource

log = get_logger(__name__)
_NUM = re.compile(r"\d+(?:[.,+/]\d+)*")
TITLE_MAX = 90
DEFAULT_ACTION = "Officer to verify against the source documents and clarify or correct the DPR."


def _scan_only(store: Store, iss: RawIssue) -> bool:
    """True when every evidence page was read by OCR, where a digit misread can fake a discrepancy."""
    srcs = {(e.doc_id, e.page_no) for e in iss.evidence}
    ocr = {(p.doc_id, p.page_no) for d in {x for x, _ in srcs} for p in store.pages(d) if p.source is TextSource.OCR}
    return bool(srcs) and srcs <= ocr


def template_wording(issue: RawIssue) -> tuple[str, str, str]:
    """(title, description, suggested_action) built only from issue fields."""
    title = issue.summary[:TITLE_MAX]
    parts = [issue.summary]
    if issue.expected and issue.observed:
        parts.append(f"Expected: {issue.expected}. Observed: {issue.observed}.")
    if issue.delta:
        parts.append(f"Difference: {issue.delta}.")
    return title, " ".join(parts), issue.action_hint or DEFAULT_ACTION


def _issue_numbers(issue: RawIssue) -> set[str]:
    blob = " ".join([issue.summary, issue.expected or "", issue.observed or "", issue.delta or ""]
                    + [e.quote + " " + (e.value or "") for e in issue.evidence])
    return set(_NUM.findall(blob))


def numbers_supported(text: str, issue: RawIssue) -> bool:
    """True if every number in ``text`` appears in the issue's evidence/expected/observed."""
    allowed = _issue_numbers(issue)
    return all(n in allowed for n in _NUM.findall(text))


class _Item(BaseModel):
    idx: int
    title: str
    description: str
    suggested_action: str


class _Words(BaseModel):
    items: list[_Item]


def llm_wording(client, issues: list[RawIssue]) -> dict[int, tuple[str, str, str]]:  # noqa: ANN001
    """Ask the LLM to word issues; discard any item whose numbers are not supported."""
    from dpr.llm.prompts import word_findings_prompt
    out: dict[int, tuple[str, str, str]] = {}
    try:
        res = client.complete_json("word_findings", word_findings_prompt(issues), _Words)
    except Exception as e:  # noqa: BLE001 - any LLM failure falls back to templates
        log.warning("LLM wording failed: %s", e)
        return out
    for it in res.items:
        if 0 <= it.idx < len(issues) and numbers_supported(it.title + " " + it.description, issues[it.idx]):
            out[it.idx] = (it.title[:TITLE_MAX], it.description, it.suggested_action)
    return out


def _fid(run_id: str, issue: RawIssue, n: int) -> str:
    key = issue.check_id + issue.summary + "".join(e.doc_id + str(e.page_no) + e.quote[:40] for e in issue.evidence)
    return "F-" + hashlib.sha1(f"{run_id}{n}{key}".encode()).hexdigest()[:10]


def to_findings(store: Store, client, run_id: str, issues: list[RawIssue], policy: Policy,  # noqa: ANN001
                use_llm: bool = False) -> list[Finding]:
    """Convert issues to Findings with severity and wording.

    Args:
        store: store (for requirement lookup).
        client: LLMClient or None.
        run_id: current run.
        issues: grounded issues.
        policy: severity policy.
        use_llm: allow LLM wording.

    Returns:
        Findings, each tagged FOR OFFICER REVIEW.
    """
    reqs = {r.req_id: r for r in store.requirements()}
    llm: dict[int, tuple[str, str, str]] = {}
    if use_llm and client is not None and client.available():
        for i in range(0, len(issues), 20):
            llm.update({i + k: v for k, v in llm_wording(client, issues[i:i + 20]).items()})
    out = []
    for n, iss in enumerate(issues):
        req = reqs.get(iss.requirement_id) if iss.requirement_id else None
        title, desc, act = llm.get(n) or template_wording(iss)
        sev = assign(iss, req, policy)
        if _scan_only(store, iss):
            sev, desc = Severity.ADVISORY, desc + " Read from a scanned image (OCR), so check the original page before relying on it."
        out.append(Finding(finding_id=_fid(run_id, iss, n), run_id=run_id, check_id=iss.check_id,
                           category=iss.category, severity=sev, title=title,
                           description=desc, suggested_action=act, evidence=iss.evidence, requirement=req,
                           expected=iss.expected, observed=iss.observed, delta=iss.delta,
                           wording_source="llm" if n in llm else "template"))
    return out
