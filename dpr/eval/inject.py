"""Seed synthetic errors into COPIES of the data (never the originals)."""
from __future__ import annotations

import random
import shutil
from dataclasses import dataclass
from pathlib import Path

import openpyxl
import pymupdf

from dpr.db.store import Store
from dpr.log import get_logger
from dpr.models import DocType
from dpr.validate._util import range_tables

log = get_logger(__name__)
SKIP_COPY = ("Plan & Profile", "Road Furniture", "Traffic Survey", "Pavement")
LEN_DELTA_M = 30
SHIFT_M = 60
AMOUNT_FACTOR = 1.05
Y_TOL = 3.0


@dataclass
class SeededError:
    kind: str
    family: str           # expected check family prefix, e.g. "CONT"
    doc_name: str
    page_no: int | None
    sheet: str | None
    cell_ref: str | None
    chainage_m: float | None
    description: str


def copy_data(src: Path, dst: Path) -> None:
    """Copy documents (without the huge drawing/survey PDFs) to ``dst``."""
    if dst.exists():
        shutil.rmtree(dst)
    for p in src.rglob("*"):
        if p.is_file() and not p.name.startswith(".") and not any(s in str(p) for s in SKIP_COPY) \
                and p.suffix.lower() in (".pdf", ".xlsx", ".pptx", ".kmz"):
            t = dst / p.relative_to(src)
            t.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, t)


def mutate_pdf_text(path: Path, page_no: int, anchor: str, old: str, new: str) -> bool:
    """Replace ``old`` by ``new`` on the same text line as ``anchor`` (redact + re-insert). In place.

    Returns:
        True if a replacement was made.
    """
    pdf = pymupdf.open(path)
    try:
        pg = pdf.load_page(page_no - 1)
        words = pg.get_text("words")
        r = next((pymupdf.Rect(h[:4]) for a in words if a[4] == anchor for h in words
                  if h[4] == old and abs(h[1] - a[1]) <= Y_TOL and h is not a), None)
        if r is None:
            return False
        r = pymupdf.Rect(r.x0 + 0.5, r.y0 + 0.5, r.x1 - 0.5, r.y1 - 0.5)
        pg.add_redact_annot(r, fill=(1, 1, 1))
        pg.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE, graphics=pymupdf.PDF_REDACT_LINE_ART_NONE)
        size = max(5.0, r.height * 0.7)
        width = pymupdf.get_text_length(new, fontname="helv", fontsize=size)
        pg.insert_text(((r.x0 + r.x1 - width) / 2, r.y1 - 1.5), new, fontsize=size)
        pdf.save(str(path) + ".tmp", garbage=1)
    finally:
        pdf.close()
    Path(str(path) + ".tmp").replace(path)
    return True


def mutate_xlsx_cell(path: Path, sheet: str, ref: str, factor: float) -> bool:
    """Multiply a numeric cell by ``factor`` (values-only copy; formulas are not needed for the eval)."""
    wb = openpyxl.load_workbook(path, data_only=True)
    try:
        c = wb[sheet][ref]
        if not isinstance(c.value, (int, float)):
            return False
        c.value = c.value * factor
        wb.save(path)
    finally:
        wb.close()
    return True


def _tcs_rows(store: Store):  # noqa: ANN202
    for rt in range_tables(store):
        d = next(d for d in store.documents() if d.doc_id == rt.doc_id)
        if len(rt.rows) >= 100 and d.doc_type is DocType.PDF:
            return d, rt
    raise LookupError("no long chainage schedule found")


def inject_all(src_root: Path, dst_root: Path, seed: int, store: Store) -> list[SeededError]:
    """Copy data and seed errors: length changes, shifted chainages, inflated amounts.

    Args:
        src_root: original data root.
        dst_root: destination (recreated).
        seed: RNG seed.
        store: store ingested from the ORIGINAL data (to locate rows).

    Returns:
        Ground-truth list.
    """
    rnd = random.Random(seed)
    copy_data(src_root, dst_root)
    seeded: list[SeededError] = []
    doc, rt = _tcs_rows(store)
    path = next(dst_root.rglob(doc.name))
    for kind, family in (("length", "CONT"), ("shift_to", "CONT")):
        for idx in rnd.sample(range(5, len(rt.rows) - 5), 4):
            seeded += _seed_tcs(path, doc.name, rt.rows[idx], kind, family)
    seeded += _seed_amounts(store, dst_root, rnd)
    log.info("seeded %d errors", len(seeded))
    return seeded


def _seed_tcs(path: Path, name: str, row, kind: str, family: str) -> list[SeededError]:  # noqa: ANN001
    anchor = row.ch_from.raw
    if kind == "length" and row.length_stated_m is not None:
        old, new = str(int(row.length_stated_m)), str(int(row.length_stated_m) + LEN_DELTA_M)
    else:
        old = row.ch_to.raw
        new = f"{int(row.ch_to.metres + SHIFT_M) // 1000}+{int(row.ch_to.metres + SHIFT_M) % 1000:03d}"
    if not mutate_pdf_text(path, row.evidence.page_no, anchor, old, new):
        return []
    return [SeededError(kind, family, name, row.evidence.page_no, None, None, row.ch_from.metres,
                        f"{kind}: {old} -> {new} at {anchor}")]


def _seed_amounts(store: Store, dst_root: Path, rnd: random.Random) -> list[SeededError]:
    from dpr.validate.arithmetic import _AMT, _QTY, _RATE, _col, _num
    out: list[SeededError] = []
    cands = []
    for t in store.tables():
        if not t.sheet or not t.cell_refs:
            continue
        q, r, a = _col(t, _QTY), _col(t, _RATE), _col(t, _AMT)
        if None in (q, r, a):
            continue
        for i, row in enumerate(t.rows):
            if _num(row[q]) and _num(row[r]) and _num(row[a]) and _num(row[a]) > 1000:
                cands.append((t, i, a))
    for t, i, a in rnd.sample(cands, min(4, len(cands))):
        doc = next(d for d in store.documents() if d.doc_id == t.doc_id)
        p = next(dst_root.rglob(doc.name))
        ref = t.cell_refs[i][a]
        if mutate_xlsx_cell(p, t.sheet, ref, AMOUNT_FACTOR):
            out.append(SeededError("amount", "ARITH", doc.name, None, t.sheet, ref, None, f"amount x{AMOUNT_FACTOR} at {ref}"))
    return out
