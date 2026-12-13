"""Orchestration and CLI: ingest -> extract -> (rules) -> validate -> findings."""
from __future__ import annotations

import argparse
import os
import time
from dataclasses import dataclass, field
from pathlib import Path

from config.settings import DEFAULT_DB, SEVERITY_POLICY, load_settings
from dpr.db.store import Store
from dpr.extract.identity import identity_facts, majority_identity, segment_ranges, table_extent_facts
from dpr.extract.kv_extractor import extract_kv
from dpr.extract.range_tables import range_table_facts
from dpr.extract.table_facts import table_facts
from dpr.resolve.entity_resolver import resolve as resolve_entities
from dpr.findings.generator import to_findings
from dpr.findings.grounding import filter_grounded
from dpr.findings.severity import load_policy
from dpr.ingest.registry import ingest_all
from dpr.log import get_logger
from dpr.models import DocType, Extractor, Finding, RawIssue
from dpr.validate import ALL_CHECKS
from dpr.validate._util import range_tables

log = get_logger(__name__)
ALL_STAGES = ["ingest", "extract", "rules", "validate", "findings"]
KV_DOC_TYPES = (DocType.PDF, DocType.PPTX)


@dataclass
class RunSummary:
    run_id: str = ""
    seconds: float = 0.0
    counts: dict[str, int] = field(default_factory=dict)
    check_counts: dict[str, int] = field(default_factory=dict)
    findings: int = 0
    dropped_ungrounded: int = 0
    llm_calls: int = 0
    cache_hits: int = 0
    notes: list[str] = field(default_factory=list)


def extract_all(store: Store) -> dict[str, int]:
    """Deterministic fact extraction (kv, identity, range tables); idempotent.

    Returns:
        Fact counts by extractor.
    """
    for ex in (Extractor.KV, Extractor.IDENTITY):
        store.clear_facts(ex.value)
    store.con.execute("DELETE FROM facts WHERE extractor='table' AND attribute!='cell_error'")
    store.con.execute("DELETE FROM entity_aliases WHERE approved=0")
    store.con.commit()
    n = {"kv": 0, "identity": 0, "table": 0}
    for doc in store.documents():
        if doc.doc_type not in KV_DOC_TYPES:
            continue
        for page in store.pages(doc.doc_id):
            n["identity"] += store.add_facts(identity_facts(page))
            n["kv"] += store.add_facts(extract_kv(page))
    n["identity"] += store.add_facts(table_extent_facts(store))
    for rt in range_tables(store):
        n["table"] += store.add_facts(range_table_facts(rt))
    n["table"] += store.add_facts(table_facts(store))
    tag_projects(store)
    resolve_entities(store)
    return n


def tag_projects(store: Store) -> None:
    """Tag pages of multi-project documents by their dominant NH token (regex segmentation)."""
    ident = majority_identity(store)
    if not ident:
        return
    for doc in store.documents():
        segs = segment_ranges(store, doc.doc_id, ident.nh)
        foreign = [s for s in segs if s[2] != ident.nh and s[1] - s[0] + 1 >= 3]
        for a, b, tag in foreign:
            store.set_page_tags(doc.doc_id, a, b, tag)


def run_validators(store: Store) -> tuple[list[RawIssue], dict[str, int]]:
    """Run every registered check; one failing check never stops the run."""
    issues: list[RawIssue] = []
    counts: dict[str, int] = {}
    for name, fn in ALL_CHECKS:
        try:
            got = fn(store)
        except Exception as e:  # noqa: BLE001 - isolate a broken validator, log it, keep going
            log.error("validator %s failed: %s", name, e, exc_info=True)
            got = []
            counts[name + " (ERROR)"] = 0
        counts[name] = len(got)
        issues += got
    return issues, counts


def run(data_root: Path, db_path: Path = DEFAULT_DB, *, use_llm: bool = True,
        stages: set[str] | None = None) -> RunSummary:
    """Run the pipeline.

    Args:
        data_root: folder with the DPR documents.
        db_path: sqlite file.
        use_llm: use LLM stages when keys exist.
        stages: subset of ALL_STAGES (default all).

    Returns:
        RunSummary.
    """
    t0, stages = time.time(), stages or set(ALL_STAGES)
    store, summ = Store(db_path), RunSummary()
    summ.run_id = store.start_run(data_root)
    client = _client(use_llm, summ)
    if "ingest" in stages:
        st = ingest_all(store, Path(data_root))
        summ.notes += [f"ingest failed: {x}" for x in st.failed]
    if "extract" in stages:
        summ.counts = extract_all(store)
    if "rules" in stages and client:
        _llm_stages(store, client, summ)
    issues: list[RawIssue] = []
    from dpr.validate import table_rules
    table_rules.ENABLED = client is not None          # the DSPy column mapper is an LLM stage: off for --no-llm
    if "validate" in stages:
        issues, summ.check_counts = run_validators(store)
    if "findings" in stages:
        grounded, summ.dropped_ungrounded = filter_grounded(store, issues)
        findings: list[Finding] = to_findings(store, client, summ.run_id, grounded,
                                              load_policy(SEVERITY_POLICY), use_llm=bool(client))
        summ.findings = store.add_findings(summ.run_id, findings)
    summ.seconds = round(time.time() - t0, 1)
    if client:
        summ.llm_calls, summ.cache_hits = client.calls, client.cache_hits
    store.finish_run(summ.run_id, {"llm_calls": summ.llm_calls, "cache_hits": summ.cache_hits,
                                   "check_counts": summ.check_counts, "dropped": summ.dropped_ungrounded,
                                   "notes": summ.notes, "seconds": summ.seconds})
    return summ


def _client(use_llm: bool, summ: RunSummary):  # noqa: ANN202
    if not use_llm:
        return None
    settings = load_settings()
    if not (settings.llm_enabled or os.getenv("OLLAMA_MODEL")):
        summ.notes.append("No LLM key configured: deterministic checks only.")
        return None
    from dpr.llm.client import build_client
    return build_client(settings)


def _llm_stages(store: Store, client, summ: RunSummary) -> None:  # noqa: ANN001
    from dpr.extract.llm_facts import extract_all_llm
    from dpr.extract.project_extent import extract_project_extent
    from dpr.extract.prose_counts import extract_prose_counts
    from dpr.rules.requirement_extractor import extract_requirements
    stages = (("llm_facts", extract_all_llm), ("prose_counts", lambda st, cl: extract_prose_counts(st, cl.s)),
              ("project_extent", lambda st, cl: extract_project_extent(st, cl.s)),
              ("resolve", resolve_entities), ("requirements", extract_requirements))
    for name, fn in stages:
        try:
            fn(store, client)
        except Exception as e:  # noqa: BLE001 - LLM stages are optional; degrade gracefully
            log.error("%s failed: %s", name, e, exc_info=True)
            summ.notes.append(f"{name} failed: {e}")


def main() -> None:
    """CLI entry point."""
    ap = argparse.ArgumentParser(description="DPR review assistant pipeline")
    ap.add_argument("--data", default="data")
    ap.add_argument("--db", default=str(DEFAULT_DB))
    ap.add_argument("--no-llm", action="store_true")
    ap.add_argument("--stage", default=",".join(ALL_STAGES))
    a = ap.parse_args()
    s = run(Path(a.data), Path(a.db), use_llm=not a.no_llm, stages=set(a.stage.split(",")))
    log.info("run %s done in %.1fs: %d findings, checks=%s, notes=%s", s.run_id, s.seconds, s.findings,
             s.check_counts, s.notes)


if __name__ == "__main__":
    main()
