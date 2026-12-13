"""REQ-TABLE: learned requirements applied row by row to any table whose columns match the requirement.

A DSPy module maps table column headers to requirement parameters and condition names, so column names do not have to
match a fixed layout. The comparison itself is plain code.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from config.settings import GEMINI2_MODEL, GEMINI_MODEL, MAX_EVIDENCE, load_settings
from dpr.db.store import Store
from dpr.log import get_logger
from dpr.models import Category, Evidence, Operator, RawIssue, Requirement, RuleStatus, TableRecord
from dpr.resolve.entity_resolver import normalise_label
from dpr.validate._util import doc_names
from dpr.validate.compliance import _holds, _req_evidence

log = get_logger(__name__)
GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta"   # explicit: a stray GEMINI_API_BASE in the environment breaks it
_NUM = re.compile(r"-?\d+(?:\.\d+)?")
MIN_ROWS = 3
NUMERIC_SHARE = 0.6        # a column is numeric if this share of its filled cells parse as numbers
MAX_HEADERS = 14           # wider tables are layouts, not data tables
MAX_MAP_CALLS = 40         # LLM calls per run; answers are cached on disk so reruns are free
CACHE_FILE = Path(".cache") / "dspy_columns.json"
NUMERIC_OPS = {Operator.GE, Operator.LE, Operator.EQ}
_cache: dict[tuple, dict[str, str]] = {}
_calls = [0]               # LLM calls made in this process
ENABLED = True            # pipeline switches this off for --no-llm runs


def _num(s: str) -> float | None:
    m = _NUM.search((s or "").replace(",", ""))
    return float(m.group()) if m else None


def _tokens(s: str) -> set[str]:
    return {t for t in normalise_label(s).split(".") if t}


def _dspy_ok() -> bool:
    try:
        import dspy  # noqa: F401
    except ImportError:
        log.info("dspy not installed: column-mapped table rules skipped (pip install -r requirements-optional.txt)")
        return False
    return True


def _lms() -> list:  # noqa: ANN202
    """One DSPy LM per configured Gemini key (key 1 first, then key 2), so a quota error falls through to the next."""
    import os

    import certifi
    import dspy
    os.environ.setdefault("SSL_CERT_FILE", certifi.where())   # dspy's HTTP client does not use the system store
    s = load_settings()
    return [dspy.LM(f"gemini/{m}", api_key=k, api_base=GEMINI_API_BASE, temperature=0)
            for k, m in ((s.gemini_key, GEMINI_MODEL), (s.gemini_key2, GEMINI2_MODEL)) if k]


def map_columns(headers: list[str], names: list[str]) -> dict[str, str]:
    """DSPy: which table header is which requirement parameter / condition name (only clear matches)."""
    key = (tuple(headers), tuple(names))
    if key in _cache:
        return _cache[key]
    disk = _disk_load()
    dkey = hashlib.sha1(json.dumps(key).encode()).hexdigest()
    if dkey in disk:
        _cache[key] = disk[dkey]
        return _cache[key]
    if not _dspy_ok():
        return {}
    if _calls[0] >= MAX_MAP_CALLS:
        log.warning("dspy column mapping call cap (%d) reached; remaining tables skipped", MAX_MAP_CALLS)
        return {}
    _calls[0] += 1
    import dspy

    class MapColumns(dspy.Signature):
        """Match table column headers to the given parameter names. Return only clear matches (same physical quantity)."""
        headers: list[str] = dspy.InputField()
        names: list[str] = dspy.InputField(desc="parameter and condition names, e.g. 'radius', 'design_speed'")
        mapping: dict[str, str] = dspy.OutputField(desc="header text -> name; omit headers with no clear match")

    out: dict[str, str] = {}
    ok = False
    for lm in _lms():
        try:
            with dspy.context(lm=lm):
                raw = dspy.Predict(MapColumns)(headers=headers, names=names).mapping
            out, ok = {h: n for h, n in raw.items() if h in headers and n in names}, True
            break
        except Exception as e:  # noqa: BLE001 - optional layer; try the next key
            log.warning("dspy column mapping failed: %s", str(e)[:120])
    if not ok:
        return {}                        # failures are never cached
    _cache[key] = out
    disk[dkey] = out
    CACHE_FILE.parent.mkdir(exist_ok=True)
    CACHE_FILE.write_text(json.dumps(disk))
    return out


def _disk_load() -> dict:
    try:
        return json.loads(CACHE_FILE.read_text())
    except (OSError, ValueError):
        return {}


def _cond_values(req: Requirement) -> dict[str, float]:
    return {k: v for k, raw in req.conditions.items() if (v := _num(str(raw))) is not None}


def _numeric_cols(t: TableRecord) -> int:
    n = 0
    for j in range(len(t.header)):
        vals = [r[j] for r in t.rows if j < len(r) and r[j].strip()]
        n += bool(vals) and sum(_num(v) is not None for v in vals) / len(vals) >= NUMERIC_SHARE
    return n


def _candidate(t: TableRecord, names: list[str]) -> bool:
    """Wording-independent filter: enough rows and at least as many numeric columns as names to map."""
    return len(t.rows) >= MIN_ROWS and _numeric_cols(t) >= len(names) and len(t.header) <= MAX_HEADERS


def _issue(store: Store, t: TableRecord, i: int, req: Requirement, pcol: int, v: float, rv: float) -> RawIssue:
    quote = " | ".join(c for c in t.rows[i] if c)[:300]
    ev = Evidence(doc_id=t.doc_id, doc_name=doc_names(store).get(t.doc_id, t.doc_id), page_no=t.page_no, sheet=t.sheet,
                  cell_ref=t.cell_refs[i][pcol] if t.cell_refs and len(t.cell_refs[i]) > pcol else None,
                  table_ref=(t.sheet or "").strip(), quote=quote, value=str(v))
    cond = ", ".join(f"{k}={x:g}" for k, x in _cond_values(req).items())
    return RawIssue(check_id="REQ-TABLE", category=Category.COMPLIANCE, requirement_id=req.req_id,
                    summary=f"{req.parameter} {v:g} violates the requirement ({req.operator.value} {rv:g} {req.unit or ''}"
                            f"{', ' + cond if cond else ''})".replace("  ", " "),
                    evidence=[_req_evidence(store, req), ev], expected=f"{req.operator.value} {rv:g} {req.unit or ''}".strip(),
                    observed=f"{v:g}", delta=f"{v - rv:+g}", magnitude=abs(v - rv),
                    action_hint="Check the row against the requirement or document the departure.")


def check_table_rules(store: Store) -> list[RawIssue]:
    """Apply numeric requirements to table rows (conditions evaluated from sibling columns).

    Args:
        store: populated store with requirements.

    Returns:
        One issue per violating row, capped.
    """
    out: list[RawIssue] = []
    if not ENABLED:
        return out
    for req in store.requirements({RuleStatus.VERIFIED, RuleStatus.APPROVED, RuleStatus.UNVERIFIED}):   # unverified stay Advisory
        rv = _num(str(req.value)) if req.value is not None else None
        if rv is None or req.operator not in NUMERIC_OPS:
            continue
        conds = _cond_values(req)
        if not conds:     # unconditional rules are handled by the fact-based compliance check
            continue
        names = [req.parameter, *conds]
        for t in store.tables():
            if not _candidate(t, names):
                continue
            m = map_columns(t.header, names)
            inv = {n: h for h, n in m.items()}
            if req.parameter not in inv or any(c not in inv for c in conds):
                continue
            pcol = t.header.index(inv[req.parameter])
            ccol = {c: t.header.index(inv[c]) for c in conds}
            for i, row in enumerate(t.rows):
                v = _num(row[pcol])
                if v is None or any(_num(row[j]) != x for (c, j), x in zip(ccol.items(), conds.values())):
                    continue
                if not _holds(req.operator, v, rv, req.value_max):
                    out.append(_issue(store, t, i, req, pcol, v, rv))
    return out[: MAX_EVIDENCE * 10]
