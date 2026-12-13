"""CURVE-SPEED: design speed / minimum radius consistency inside curve tables (no code values hard-coded)."""
from __future__ import annotations

import re
from collections import Counter, defaultdict

from config.settings import MAX_EVIDENCE
from dpr.db.store import Store
from dpr.models import Category, Evidence, RawIssue, TableRecord
from dpr.validate._util import doc_names

MAJORITY_MIN = 0.6           # the usual minimum radius for a speed must cover this share of its rows
MIN_ROWS_PER_SPEED = 3       # need a few rows before a "usual" value means anything
_NUM = re.compile(r"-?\d+(?:\.\d+)?")


def _num(s: str) -> float | None:
    m = _NUM.search((s or "").replace(",", ""))
    return float(m.group()) if m else None


def _cols(t: TableRecord) -> dict[str, int] | None:
    """Column indexes of speed / radius / minimum radius, or None when the table lacks them."""
    lab = [h.strip().lower() for h in t.header]
    find = lambda pred: next((i for i, h in enumerate(lab) if pred(h)), None)  # noqa: E731
    c = {"speed": find(lambda h: "design speed" in h), "radius": find(lambda h: h == "radius"),
         "minr": find(lambda h: h == "minimum radius"), "start": find(lambda h: h.startswith("start station"))}
    return c if None not in (c["speed"], c["minr"]) else None


def _evidence(store: Store, t: TableRecord, i: int, c: dict[str, int]) -> Evidence:
    cols = sorted(x for x in (c["start"], c["radius"], c["minr"], c["speed"]) if x is not None)
    quote = " | ".join(t.rows[i][k] for k in cols if t.rows[i][k])
    return Evidence(doc_id=t.doc_id, doc_name=doc_names(store).get(t.doc_id, t.doc_id), page_no=t.page_no, sheet=t.sheet,
                    cell_ref=t.cell_refs[i][0] if t.cell_refs else None, table_ref=(t.sheet or "").strip(),
                    quote=quote[:300] or "(empty row)")


def _rows(t: TableRecord, c: dict[str, int]) -> list[tuple[int, float, float]]:
    out = []
    for i, r in enumerate(t.rows):
        sp, mr = _num(r[c["speed"]]), _num(r[c["minr"]])
        if sp is not None and mr is not None:
            out.append((i, sp, mr))
    return out


def _speed_map_issues(store: Store, t: TableRecord, c: dict[str, int]) -> list[RawIssue]:
    by_speed: dict[float, list[tuple[int, float]]] = defaultdict(list)
    for i, sp, mr in _rows(t, c):
        by_speed[sp].append((i, mr))
    out = []
    for sp, rows in by_speed.items():
        usual, n = Counter(m for _, m in rows).most_common(1)[0]
        if len(rows) < MIN_ROWS_PER_SPEED or n / len(rows) < MAJORITY_MIN:
            continue
        for i, mr in rows:
            if mr != usual:
                out.append(RawIssue(
                    check_id="CURVE-SPEED", category=Category.CONSISTENCY,
                    summary=f"Design speed {sp:g} km/h uses minimum radius {mr:g} m here but {usual:g} m in {n} of {len(rows)} rows",
                    evidence=[_evidence(store, t, i, c)], expected=f"{usual:g} m", observed=f"{mr:g} m",
                    delta=f"{abs(mr - usual):g} m", magnitude=abs(mr - usual) / usual,
                    action_hint="Check that the design speed and the minimum-radius value in this curve row belong together."))
    return out


def _below_min_issues(store: Store, t: TableRecord, c: dict[str, int]) -> list[RawIssue]:
    if c["radius"] is None:
        return []
    out = []
    for i, r in enumerate(t.rows):
        rad, mr = _num(r[c["radius"]]), _num(r[c["minr"]])
        if rad is not None and mr is not None and rad < mr:
            out.append(RawIssue(
                check_id="CURVE-SPEED", category=Category.CONSISTENCY,
                summary=f"Curve radius {rad:g} m is below the stated minimum radius {mr:g} m",
                evidence=[_evidence(store, t, i, c)], expected=f">= {mr:g} m", observed=f"{rad:g} m",
                delta=f"{mr - rad:g} m", magnitude=(mr - rad) / mr,
                action_hint="Increase the radius or justify a lower design speed for this curve."))
    return out


def check_curve_speed(store: Store) -> list[RawIssue]:
    """Flag curve rows whose minimum radius disagrees with the usual one for their design speed, or whose radius is below it.

    Args:
        store: populated store.

    Returns:
        Raw issues, capped per table.
    """
    out: list[RawIssue] = []
    for t in store.tables():
        c = _cols(t)
        if c:
            out += (_speed_map_issues(store, t, c) + _below_min_issues(store, t, c))[:MAX_EVIDENCE]
    return out
