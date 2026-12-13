"""Canonical keys for fact labels: deterministic merge, optional LLM clustering, officer aliases."""
from __future__ import annotations

import re

from pydantic import BaseModel

from config.settings import REL_TOL_AGREE
from dpr.db.store import Store
from dpr.log import get_logger

log = get_logger(__name__)
_STOP = {"nos", "no", "the", "of", "and", "for", "km", "total", "proposed", "existing", "table", "sr"}
_JACCARD = 0.8
MAX_LABELS_PER_CALL = 300


STEM_LEN = 5


def _stem(w: str) -> str:
    return w[:STEM_LEN]


def normalise_label(s: str) -> str:
    """Lower-case, strip punctuation/stop words, stem plurals, sort tokens."""
    body = re.sub(r"\([^)]*\)", " ", s) if re.sub(r"\([^)]*\)", "", s).strip() else s
    toks = {_stem(w) for w in re.findall(r"[a-z]{2,}", body.lower())} - _STOP
    return ".".join(sorted(toks)) or "unknown"


def _acronyms(s: str) -> set[str]:
    return {a.lower() for a in re.findall(r"\b[A-Z]{2,5}\b", s)} - {"NH", "KM", "NOS", "TCS", "RHS", "LHS"}


def distinct_labels(store: Store) -> list[tuple[str, str]]:
    """Distinct (subject, attribute) pairs of value-like facts."""
    rows = store.con.execute("SELECT DISTINCT subject, attribute FROM facts WHERE attribute IN "
                             "('value','row_count','count') AND subject != ''").fetchall()
    return [(r[0], r[1]) for r in rows]


def _same(a: str, b: str) -> bool:
    if _acronyms(a) & _acronyms(b):
        return True
    ta, tb = set(normalise_label(a).split(".")), set(normalise_label(b).split("."))
    return bool(ta and tb) and len(ta & tb) / len(ta | tb) >= _JACCARD


def cluster_deterministic(labels: list[str]) -> dict[str, str]:
    """Union labels that share an acronym or have Jaccard >= 0.5; key = shortest normalised member."""
    parent = {lab: lab for lab in labels}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for i, a in enumerate(labels):
        for b in labels[i + 1:]:
            if _same(a, b):
                parent[find(a)] = find(b)
    groups: dict[str, list[str]] = {}
    for lab in labels:
        groups.setdefault(find(lab), []).append(lab)
    out = {}
    for members in groups.values():
        acr = sorted({a for m in members for a in _acronyms(m)})
        key = "ent." + (acr[0] if acr else min((normalise_label(m) for m in members), key=len))
        out.update({m: key for m in members})
    return out


class _Cluster(BaseModel):
    canonical_key: str
    members: list[int]


class _Clusters(BaseModel):
    clusters: list[_Cluster]


def resolve(store: Store, client=None) -> dict[str, str]:  # noqa: ANN001
    """Assign canonical_key to facts. Officer aliases win; then LLM (if available) or deterministic merge.

    Args:
        store: populated store.
        client: optional LLMClient.

    Returns:
        Mapping 'subject|attribute' -> key (also written to the facts table).
    """
    pairs = distinct_labels(store)
    subjects = sorted({s for s, _ in pairs})
    det = cluster_deterministic(subjects)
    keys = dict(det)
    if client is not None and client.available():
        keys.update(_llm_clusters(client, subjects))
    officer = store.alias_map(approved_only=True)
    mapping = {f"{s}|{a}": officer.get(s, keys.get(s, det[s])) + f".{a}" for s, a in pairs}
    store.set_canonical_keys(mapping)
    for s in subjects:
        store.put_alias(s, keys.get(s, det[s]), "llm" if client else "rule", approved=False) if s not in officer else None
    return mapping


def _llm_clusters(client, subjects: list[str]) -> dict[str, str]:  # noqa: ANN001
    from dpr.llm.prompts import resolve_entities_prompt
    out: dict[str, str] = {}
    for i in range(0, len(subjects), MAX_LABELS_PER_CALL):
        chunk = subjects[i:i + MAX_LABELS_PER_CALL]
        try:
            res = client.complete_json("resolve_entities", resolve_entities_prompt(chunk), _Clusters)
        except Exception as e:  # noqa: BLE001 - fall back to deterministic keys
            log.warning("LLM entity resolution failed: %s", e)
            continue
        for c in res.clusters:
            for idx in c.members:
                if 0 <= idx < len(chunk):
                    out[chunk[idx]] = c.canonical_key
    return out


def merge_alias(store: Store, alias: str, key: str) -> None:
    """Officer merge: ``alias`` now resolves to ``key`` (approved, reused in later projects)."""
    store.put_alias(alias, key, "officer", approved=True)


_ = REL_TOL_AGREE
