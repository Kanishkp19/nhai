"""Range-table continuity: gaps, overlaps, stated lengths, totals, mergeable rows."""
from __future__ import annotations

from config.settings import CH_TOL_M, MAX_EVIDENCE
from dpr.db.store import Store
from dpr.models import Category, RangeRow, RangeTable, RawIssue
from dpr.normalize.chainage import format_chainage
from dpr.validate._util import is_contiguous, is_partition, range_tables


def _fmt(m: float) -> str:
    return format_chainage(m)


def _gap_overlap(rt: RangeTable) -> list[RawIssue]:
    out = []
    rows = sorted(rt.rows, key=lambda r: r.ch_from.metres)
    for a, b in zip(rows, rows[1:]):
        d = b.ch_from.metres - a.ch_to.metres
        if abs(d) <= CH_TOL_M:
            continue
        gap = d > 0
        out.append(RawIssue(
            check_id="CONT-GAP" if gap else "CONT-OVERLAP", category=Category.CONTINUITY,
            summary=(f"{'Gap' if gap else 'Overlap'} of {abs(d):.0f} m between {_fmt(a.ch_to.metres)} and "
                     f"{_fmt(b.ch_from.metres)} in '{rt.caption or 'range table'}'"),
            evidence=[a.evidence, b.evidence], expected=f"next row starts at {_fmt(a.ch_to.metres)}",
            observed=f"next row starts at {_fmt(b.ch_from.metres)}", delta=f"{d:+.0f} m", magnitude=abs(d),
            action_hint="Confirm the chainages of the adjacent rows and correct the schedule."))
    return out


LEN_AGREE_FRAC = 0.6  # a length column is "the segment length" only if most rows agree with To-From


def _length_col_is_segment(rt: RangeTable) -> bool:
    rows = [r for r in rt.rows if r.length_stated_m is not None]
    if not rows:
        return False
    ok = sum(abs(r.ch_to.metres - r.ch_from.metres - r.length_stated_m) <= CH_TOL_M for r in rows)
    return ok / len(rows) >= LEN_AGREE_FRAC


def _lengths(rt: RangeTable) -> list[RawIssue]:
    out = []
    if not _length_col_is_segment(rt):
        return out
    for r in rt.rows:
        if r.length_stated_m is None:
            continue
        calc = r.ch_to.metres - r.ch_from.metres
        if abs(calc - r.length_stated_m) > CH_TOL_M:
            out.append(RawIssue(
                check_id="CONT-LEN", category=Category.CONTINUITY,
                summary=f"Stated length differs from To-From for {_fmt(r.ch_from.metres)}-{_fmt(r.ch_to.metres)}",
                evidence=[r.evidence], expected=f"{calc:.0f} m", observed=f"{r.length_stated_m:.0f} m",
                delta=f"{r.length_stated_m - calc:+.0f} m", magnitude=abs(r.length_stated_m - calc)))
    return out


def _total(rt: RangeTable) -> list[RawIssue]:
    if rt.total_stated_m is None or rt.total_evidence is None or not _length_col_is_segment(rt):
        return []
    s = sum(r.length_stated_m if r.length_stated_m is not None else r.ch_to.metres - r.ch_from.metres
            for r in rt.rows)
    if abs(s - rt.total_stated_m) <= CH_TOL_M:
        return []
    return [RawIssue(check_id="CONT-TOTAL", category=Category.CONTINUITY,
                     summary=f"Stated total differs from the sum of rows in '{rt.caption or 'range table'}'",
                     evidence=[rt.total_evidence, rt.rows[0].evidence], expected=f"{s:.0f} m",
                     observed=f"{rt.total_stated_m:.0f} m", delta=f"{rt.total_stated_m - s:+.0f} m",
                     magnitude=abs(rt.total_stated_m - s))]


def _mergeable(rt: RangeTable) -> list[RawIssue]:
    rows: list[RangeRow] = sorted(rt.rows, key=lambda r: r.ch_from.metres)
    pairs = [(a, b) for a, b in zip(rows, rows[1:])
             if a.label and a.label == b.label and abs(b.ch_from.metres - a.ch_to.metres) <= CH_TOL_M]
    if not pairs:
        return []
    ev = [e for a, b in pairs[: MAX_EVIDENCE // 2] for e in (a.evidence, b.evidence)]
    return [RawIssue(check_id="CONT-MERGE", category=Category.CONTINUITY,
                     summary=f"{len(pairs)} adjacent rows share the same type and could be merged "
                             f"in '{rt.caption or 'range table'}'", evidence=ev,
                     action_hint="Optional: merge adjacent identical rows.")]


def check_continuity(store: Store) -> list[RawIssue]:
    """Gaps, overlaps, length and total errors for every chainage-range table.

    Args:
        store: populated store.

    Returns:
        Raw issues (gap/overlap only for tables that partition a stretch).
    """
    out: list[RawIssue] = []
    for rt in range_tables(store):
        if is_partition(rt):
            out += _gap_overlap(rt)
        if is_contiguous(rt):
            out += _mergeable(rt)
        out += _lengths(rt) + _total(rt)
    return out
