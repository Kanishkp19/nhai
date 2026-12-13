"""Match findings to seeded errors and report precision/recall."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from config.settings import EVAL_CH_TOL_M
from dpr.eval.inject import SeededError
from dpr.models import Finding
from dpr.normalize.chainage import find_chainages


FP_CHECKS = {"CONT-GAP", "CONT-OVERLAP", "CONT-LEN", "CONT-TOTAL", "ARITH-QxR"}  # checks the seeded errors target


@dataclass
class MatchResult:
    tp: list[tuple[SeededError, Finding]] = field(default_factory=list)
    fn: list[SeededError] = field(default_factory=list)
    fp: list[Finding] = field(default_factory=list)


def _sig(f: Finding) -> tuple:
    """Identity of a finding independent of its wording (LLM titles vary between runs)."""
    return (f.check_id, frozenset((e.doc_name, e.page_no, e.cell_ref) for e in f.evidence))


def _row(ref: str) -> str:
    return "".join(ch for ch in ref if ch.isdigit())


def _matches(f: Finding, s: SeededError, ch_tol_m: float) -> bool:
    if not f.check_id.startswith(s.family):
        return False
    for e in f.evidence:
        if e.doc_name != s.doc_name:
            continue
        if s.cell_ref and e.cell_ref and (e.sheet or "") == (s.sheet or "") and _row(e.cell_ref) == _row(s.cell_ref):
            return True
        if s.chainage_m is not None and any(abs(c.metres - s.chainage_m) <= ch_tol_m for c, _ in find_chainages(e.quote)):
            return True
    return False


def match(findings: list[Finding], seeded: list[SeededError], baseline: list[Finding] | None = None,
          ch_tol_m: float = EVAL_CH_TOL_M) -> MatchResult:
    """Match findings of the mutated run to seeded errors.

    Findings that also exist in ``baseline`` (same check + evidence locations) are pre-existing, not false positives.
    """
    base = {_sig(f) for f in baseline or []}
    res, used = MatchResult(), set()
    for s in seeded:
        hit = next((f for f in findings if f.finding_id not in used and _matches(f, s, ch_tol_m)), None)
        if hit:
            used.add(hit.finding_id)
            res.tp.append((s, hit))
        else:
            res.fn.append(s)
    res.fp = [f for f in findings if f.finding_id not in used and _sig(f) not in base
              and f.check_id in FP_CHECKS]
    return res


def precision_recall(r: MatchResult) -> dict[str, float]:
    """Micro precision and recall."""
    tp, fn, fp = len(r.tp), len(r.fn), len(r.fp)
    return {"tp": tp, "fn": fn, "fp": fp, "precision": tp / (tp + fp) if tp + fp else 0.0,
            "recall": tp / (tp + fn) if tp + fn else 0.0}


def write_accuracy_md(r: MatchResult, path: Path, extra: dict | None = None) -> None:
    """Write docs/accuracy.md."""
    pr = precision_recall(r)
    fam: dict[str, list[int]] = {}
    for s, _ in r.tp:
        fam.setdefault(s.family, [0, 0])[0] += 1
    for s in r.fn:
        fam.setdefault(s.family, [0, 0])[1] += 1
    lines = ["# Accuracy (seeded-error evaluation)", "",
             "Errors were injected into copies of the sample data (`python -m dpr.eval.run`). The seeded set is small and",
             "self-authored, so it is biased toward the checks implemented; treat it as a regression test, not a benchmark.", "",
             f"Overall: TP={pr['tp']}  FN={pr['fn']}  FP={pr['fp']}  precision={pr['precision']:.2f}  recall={pr['recall']:.2f}", "",
             "| Check family | Detected | Missed | Recall |", "|---|---|---|---|"]
    for k, (a, b) in sorted(fam.items()):
        lines.append(f"| {k} | {a} | {b} | {a / (a + b):.2f} |")
    lines += ["", "## Missed", *[f"- {s.kind}: {s.description} ({s.doc_name})" for s in r.fn]]
    if extra:
        lines += ["", "## Run info", *[f"- {k}: {v}" for k, v in extra.items()]]
    path.write_text("\n".join(lines) + "\n")
