"""Project extent consistency across documents, chainage systems, KML spacing."""
from __future__ import annotations

from dataclasses import dataclass

from config.settings import (CH_TOL_M, EXTENT_LEN_REL, EXTENT_NEAR_M, KML_STEP_TOL_REL, MAX_EVIDENCE)
from dpr.db.store import Store
from dpr.ingest.kml_reader import haversine_m
from dpr.models import AlignmentPoint, Category, Chainage, Evidence, RawIssue
from dpr.normalize.chainage import format_chainage
from dpr.validate._util import doc_names, fact_evidence, is_partition, majority_extent, range_tables


@dataclass
class ExtentRec:
    start: float
    end: float
    system: str
    ev: Evidence


def _collect(store: Store) -> list[ExtentRec]:
    recs = [ExtentRec(f.ch_from.metres, f.ch_to.metres, f.ch_from.system, fact_evidence(store, f))
            for f in store.facts(attribute="project_extent") if f.ch_from and f.ch_to]
    for rt in range_tables(store):
        if is_partition(rt):
            rows = sorted(rt.rows, key=lambda r: r.ch_from.metres)
            recs.append(ExtentRec(rows[0].ch_from.metres, rows[-1].ch_to.metres, rows[0].ch_from.system,
                                  rows[0].evidence))
            recs.append(ExtentRec(rows[0].ch_from.metres, rows[-1].ch_to.metres, rows[0].ch_from.system,
                                  rows[-1].evidence))
    pts = store.alignment_points()
    if pts:
        recs.append(_kml_rec(store, pts))
    return recs


def _kml_rec(store: Store, pts: list[tuple[str, float, float, float]]) -> ExtentRec:
    doc_id = pts[0][0]
    lo, hi = min(p[1] for p in pts), max(p[1] for p in pts)
    q = f"{format_chainage(lo)} {format_chainage(hi)}"
    page = store.get_page(doc_id, 1)
    quote = page.text.splitlines()[0] if page and page.text else q
    ev = Evidence(doc_id=doc_id, doc_name=doc_names(store).get(doc_id, doc_id), page_no=1, quote=quote, value=q)
    return ExtentRec(lo, hi, "design", ev)


def _classify(rec: ExtentRec, design: tuple[float, float]) -> str:
    near = abs(rec.start - design[0]) <= EXTENT_NEAR_M and abs(rec.end - design[1]) <= EXTENT_NEAR_M
    if near and rec.system != "existing":
        return "design"
    span_d, span = design[1] - design[0], rec.end - rec.start
    similar = abs(span - span_d) <= EXTENT_LEN_REL * span_d
    if similar and rec.system != "design":
        return "alt"
    return "other"


def _distinct(recs: list[ExtentRec], attr: str) -> list[ExtentRec]:
    seen: dict[tuple[float, str], ExtentRec] = {}
    for r in recs:
        seen.setdefault((round(getattr(r, attr) / CH_TOL_M), r.ev.doc_id), r)
    return list(seen.values())


def _extent_issue(recs: list[ExtentRec], attr: str, label: str) -> RawIssue | None:
    recs = [r for r in recs if not (r.ev.doc_name.lower().endswith(".kmz") and False)]
    vals = sorted({round(getattr(r, attr), 2) for r in recs})
    if len(vals) < 2 or max(vals) - min(vals) <= CH_TOL_M:
        return None
    ev = []
    for v in vals:
        ev += [r.ev.model_copy(update={"value": format_chainage(v)}) for r in _distinct(recs, attr)
               if round(getattr(r, attr), 2) == v][: MAX_EVIDENCE // len(vals) or 1]
    return RawIssue(check_id="CH-EXTENT", category=Category.CHAINAGE,
                    summary=f"Project {label} chainage differs between documents: "
                            + " vs ".join(format_chainage(v) for v in vals),
                    evidence=ev, expected=format_chainage(vals[0]), observed=format_chainage(vals[-1]),
                    delta=f"{vals[-1] - vals[0]:.0f} m", magnitude=vals[-1] - vals[0],
                    action_hint="Confirm the correct end chainage and align all documents.")


def _systems_issue(design: list[ExtentRec], alt: list[ExtentRec], store: Store) -> RawIssue | None:
    if not design or not alt:
        return None
    d, a = design[0], alt[0]
    off_s, off_e = a.start - d.start, a.end - d.end
    if abs(off_s - off_e) <= CH_TOL_M:
        return None
    if any("chainage equation" in p.text.lower() for doc in store.documents() for p in store.pages(doc.doc_id)
           if doc.doc_type.value == "pdf" and p.page_no <= 3):
        return None
    ev = [d.ev.model_copy(update={"value": f"{format_chainage(d.start)}-{format_chainage(d.end)}"}),
          a.ev.model_copy(update={"value": f"{format_chainage(a.start)}-{format_chainage(a.end)}"})]
    ev += [r.ev for r in _distinct(design[1:] + alt[1:], "start")][: MAX_EVIDENCE - 2]
    return RawIssue(
        check_id="CH-SYSTEMS", category=Category.CHAINAGE,
        summary=(f"Two chainage systems with different lengths and no chainage equation: "
                 f"{format_chainage(d.start)}-{format_chainage(d.end)} vs {format_chainage(a.start)}-"
                 f"{format_chainage(a.end)} (offsets {off_s:.0f} m at start, {off_e:.0f} m at end)"),
        evidence=ev, expected="a constant offset or a published chainage equation",
        observed=f"offset changes by {off_e - off_s:.0f} m", delta=f"{off_e - off_s:+.0f} m",
        magnitude=abs(off_e - off_s), action_hint="Furnish the chainage equation table relating existing "
        "and design chainages.")


def check_chainage_extent(store: Store) -> list[RawIssue]:
    """CH-EXTENT and CH-SYSTEMS over every collected project extent.

    Args:
        store: populated store.

    Returns:
        Raw issues.
    """
    design = majority_extent(store)
    if not design:
        return []
    groups: dict[str, list[ExtentRec]] = {"design": [], "alt": [], "other": []}
    for r in _collect(store):
        groups[_classify(r, design)].append(r)
    out = [i for i in (_extent_issue(groups["design"], "start", "start"),
                       _extent_issue(groups["design"], "end", "end")) if i]
    sysi = _systems_issue(groups["design"], groups["alt"], store)
    return out + ([sysi] if sysi else [])


def check_kml_step(store: Store) -> list[RawIssue]:
    """CH-KML-STEP: one issue summarising consecutive KML points whose map distance deviates from the chainage step."""
    pts = store.alignment_points()
    bad: list[tuple[float, float, float, float, str]] = []
    for (d1, c1, lo1, la1), (d2, c2, lo2, la2) in zip(pts, pts[1:]):
        step = c2 - c1
        if step <= 0 or d1 != d2:
            continue
        a = AlignmentPoint(chainage=Chainage(metres=c1, raw=""), lon=lo1, lat=la1)
        b = AlignmentPoint(chainage=Chainage(metres=c2, raw=""), lon=lo2, lat=la2)
        dist = haversine_m(a, b)
        if abs(dist - step) / step > KML_STEP_TOL_REL:
            bad.append((c1, c2, dist, step, d1))
    if not bad:
        return []
    bad.sort(key=lambda t: -abs(t[2] - t[3]) / t[3])
    ev = [Evidence(doc_id=d, doc_name=doc_names(store).get(d, d), page_no=1,
                   quote=f"{format_chainage(c1)} {format_chainage(c2)}", value=f"{dist:.0f} m vs {step:.0f} m")
          for c1, c2, dist, step, d in bad[:3]]
    return [RawIssue(check_id="CH-KML-STEP", category=Category.CHAINAGE,
                     summary=f"{len(bad)} of {len(pts) - 1} consecutive alignment points have a map distance that "
                             f"differs from the chainage step by more than {KML_STEP_TOL_REL:.0%}",
                     evidence=ev, expected="map distance equal to chainage step", observed=f"{len(bad)} deviating steps",
                     magnitude=float(len(bad)), action_hint="Check the alignment file against the chainage list.")]
