"""Shared helpers for validators."""
from __future__ import annotations

from collections import Counter

from config.settings import CONTIGUOUS_FRAC, CH_TOL_M, EXTENT_NEAR_M, PARTITION_MIN_ROWS
from dpr.db.store import Store
from dpr.extract.range_tables import detect_range_tables
from dpr.models import Evidence, Fact, RangeTable


def doc_names(store: Store) -> dict[str, str]:
    """doc_id -> file name (cached on the store)."""
    if not hasattr(store, "_names"):
        store._names = {d.doc_id: d.name for d in store.documents()}  # type: ignore[attr-defined]
    return store._names  # type: ignore[attr-defined]


def fact_evidence(store: Store, f: Fact, value: str | None = None) -> Evidence:
    """Evidence pointing at the fact's source span."""
    return Evidence(doc_id=f.doc_id, doc_name=doc_names(store).get(f.doc_id, f.doc_id), page_no=f.page_no,
                    sheet=f.sheet, cell_ref=f.cell_ref, quote=f.quote[:300] or f.value_raw,
                    value=value or f.value_raw)


def range_tables(store: Store) -> list[RangeTable]:
    """Range tables of the store (computed once per Store instance)."""
    if not hasattr(store, "_rt"):
        store._rt = detect_range_tables(store.documents(), store.tables())  # type: ignore[attr-defined]
    return store._rt  # type: ignore[attr-defined]


def is_contiguous(rt: RangeTable) -> bool:
    """True when most adjacent rows touch (the table partitions a stretch)."""
    rows = sorted(rt.rows, key=lambda r: r.ch_from.metres)
    if len(rows) < 3:
        return False
    touching = sum(abs(b.ch_from.metres - a.ch_to.metres) <= CH_TOL_M for a, b in zip(rows, rows[1:]))
    return touching / (len(rows) - 1) >= CONTIGUOUS_FRAC


def is_partition(rt: RangeTable) -> bool:
    """Contiguous and long enough to represent the whole project stretch."""
    return len(rt.rows) >= PARTITION_MIN_ROWS and is_contiguous(rt)


def majority_extent(store: Store) -> tuple[float, float] | None:
    """Project extent: design-system extents are grouped (500 m buckets); the group seen in most
    documents wins, ties broken by span, and the most frequent exact value represents the group."""
    groups: dict[tuple[int, int], list[tuple[float, float, str]]] = {}
    for f in store.facts(attribute="project_extent"):
        if f.ch_from and f.ch_to and f.ch_from.system == "design":
            key = (round(f.ch_from.metres / EXTENT_NEAR_M), round(f.ch_to.metres / EXTENT_NEAR_M))
            groups.setdefault(key, []).append((f.ch_from.metres, f.ch_to.metres, f.doc_id))
    if not groups:
        return None
    best = max(groups.values(), key=lambda g: (len({d for _, _, d in g}), g[0][1] - g[0][0], len(g)))
    return Counter((a, b) for a, b, _ in best).most_common(1)[0][0]


def dedupe(items: list[tuple], key_idx: int = 0) -> list[tuple]:
    """Keep first item for each distinct key (preserves order)."""
    seen, out = set(), []
    for it in items:
        k = it[key_idx]
        if k not in seen:
            seen.add(k)
            out.append(it)
    return out


def mode(values: list[float]) -> float | None:
    """Most common value."""
    return Counter(values).most_common(1)[0][0] if values else None
