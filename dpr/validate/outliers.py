"""Column-level implausible values (robust z-score)."""
from __future__ import annotations

import statistics

from config.settings import OUTLIER_MIN_VALUES, OUTLIER_Z
from dpr.db.store import Store
from dpr.extract.logical import logical_tables, row_evidence
from dpr.extract.range_tables import chainage_cols
from dpr.models import Category, DocType, RawIssue
from dpr.normalize.chainage import CH_PATTERN
from dpr.normalize.units import parse_number

MAD_SCALE = 1.4826
MIN_RATIO = 10.0
MAX_SPREAD = 0.5  # only columns whose typical values are tightly clustered (MAD/median)
MIN_VALUES = 5
SKIP_HEADER = ("sr", "s.no", "no.", "chainage", "from", "to", "skew", "length", "span", "lat", "lon")


def _col_values(rows: list[list[str]], j: int) -> list[tuple[int, float]]:
    out = []
    for i, r in enumerate(rows):
        c = r[j].strip()
        if c and not CH_PATTERN.search(c):
            v = parse_number(c)
            if v is not None:
                out.append((i, v))
    return out


def _increasing(vals: list[float]) -> bool:
    return sum(b > a for a, b in zip(vals, vals[1:])) >= 0.9 * (len(vals) - 1)


def check_outliers(store: Store) -> list[RawIssue]:
    """OUT-COL: a value far outside the rest of its numeric column (robust z and ratio to the median).

    Args:
        store: populated store.

    Returns:
        Raw issues (PDF tables only; spreadsheets hold too many natural ranges).
    """
    pdf = {d.doc_id: d for d in store.documents() if d.doc_type is DocType.PDF}
    out: list[RawIssue] = []
    for lt in logical_tables([t for t in store.tables() if t.doc_id in pdf]):
        rows, hdr = lt.rec.rows, lt.rec.header
        if not rows or not chainage_cols(lt.rec):  # only location-based schedules (rows tied to a chainage)
            continue
        for j in range(len(rows[0]) if rows else 0):
            h = (hdr[j] if j < len(hdr) else "").lower()
            if any(tok in h for tok in SKIP_HEADER):
                continue
            col = _col_values(rows, j)
            vals = [v for _, v in col]
            if len(vals) < max(OUTLIER_MIN_VALUES, MIN_VALUES) or _increasing(vals):
                continue
            med = statistics.median(vals)
            mad = statistics.median(abs(v - med) for v in vals) * MAD_SCALE
            if not med or mad / abs(med) > MAX_SPREAD:
                continue
            mad = mad or abs(med) * 0.05
            for i, v in col:
                if abs(v - med) / mad > OUTLIER_Z and med and (abs(v / med) > MIN_RATIO or abs(med / v) > MIN_RATIO if v else False):
                    out.append(RawIssue(
                        check_id="OUT-COL", category=Category.DATA_QUALITY,
                        summary=f"Implausible value {v:g} in column '{h.strip() or j + 1}' (typical value {med:g})",
                        evidence=[row_evidence(pdf[lt.rec.doc_id], lt, i)], expected=f"about {med:g}",
                        observed=f"{v:g}", magnitude=abs(v - med),
                        action_hint="Check the entry against the source drawing or the typical-section table."))
    return out
