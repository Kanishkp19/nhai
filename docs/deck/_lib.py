"""Palette and drawing helpers for the deck (kept apart from the slide content)."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageChops
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[2]
IMG, SHOTS, OUT = ROOT / "docs/deck/img", ROOT / "out/deck_shots", ROOT / "out/DPR_Review_Assistant.pptx"
rgb = RGBColor.from_string
# Clean minimalist: off-white, charcoal, royal blue and sage as the only accents.
BG, INK, MUTED, LINE = rgb("F9FAFB"), rgb("111827"), rgb("6B7280"), rgb("E5E7EB")
BLUE, SAGE, WHITE = rgb("2563EB"), rgb("6B8F71"), rgb("FFFFFF")
BLUE_T, SAGE_T, GREY_T = rgb("EAF0FE"), rgb("EBF1EC"), rgb("F3F4F6")
RED, AMBER, SLATE = rgb("B91C1C"), rgb("B45309"), rgb("6B7280")
CREAM = (0xF9, 0xFA, 0xFB)
HEAD, BODY, W, H, M = "Calibri", "Calibri", 13.333, 7.5, 0.7
SEV = {"Critical": RED, "Major": AMBER, "Minor": SAGE, "Advisory": SLATE}


def text(s, x, y, w, h, paras, size=16, color=INK, font=BODY, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
    """Text box; `paras` = list of str or (str, opts)."""
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap, tf.vertical_anchor = True, anchor
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, p in enumerate(paras):
        t, o = (p, {}) if isinstance(p, str) else p
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.alignment, para.space_after = align, Pt(o.get("space", 6))
        r = para.add_run()
        r.text = t
        r.font.name, r.font.size = o.get("font", font), Pt(o.get("size", size))
        r.font.bold, r.font.color.rgb = o.get("bold", bold), o.get("color", color)
    return tb


def card(s, x, y, w, h, fill=WHITE, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.08):
    c = s.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    c.fill.solid()
    c.fill.fore_color.rgb = fill
    if fill == WHITE:
        c.line.color.rgb = LINE
        c.line.width = Pt(0.75)
    else:
        c.line.fill.background()
    c.shadow.inherit = False
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        c.adjustments[0] = radius
    return c


def pic(s, path, x, y, w=None, h=None, rounded=True):
    p = s.shapes.add_picture(str(path), Inches(x), Inches(y), width=Inches(w) if w else None, height=Inches(h) if h else None)
    if rounded:
        p.auto_shape_type = MSO_SHAPE.ROUNDED_RECTANGLE
    return p


def crop_bg(path: Path) -> Path:
    """Trim the flat cream margin around a generated flowchart; returns a PNG in out/deck_shots."""
    im = Image.open(path).convert("RGB")
    box = ImageChops.difference(im, Image.new("RGB", im.size, CREAM)).point(lambda v: 255 if v > 24 else 0).getbbox()
    pad = 14
    im = im.crop((max(box[0] - pad, 0), max(box[1] - pad, 0), min(box[2] + pad, im.width), min(box[3] + pad, im.height)))
    out = OUT.parent / "deck_shots" / f"_{path.stem}.png"
    im.save(out)
    return out


def slide(prs, title, n, kicker, criterion, note=""):
    """Content slide: kicker, title, criterion chip (top right), footer."""
    s = prs.slides.add_slide(prs.slide_layouts[6])
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = BG
    text(s, M, 0.5, 8, 0.3, [kicker.upper()], size=11, color=BLUE, bold=True)
    text(s, M, 0.8, W - 2 * M - 3.2, 0.9, [title], size=28, color=INK, font=HEAD, bold=True)
    card(s, W - M - 3.0, 0.5, 3.0, 0.42, BLUE_T, radius=0.5)
    text(s, W - M - 3.0, 0.5, 3.0, 0.42, [criterion], size=11, color=BLUE, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    text(s, M, H - 0.42, 8, 0.25, ["DPR Review Assistant  ·  NHAI Hackathon 8.0"], size=10, color=MUTED)
    text(s, W - M - 1, H - 0.42, 1, 0.25, [str(n)], size=10, color=MUTED, align=PP_ALIGN.RIGHT)
    s.notes_slide.notes_text_frame.text = note
    return s


def table(s, x, y, rows, widths, size=12, row_h=0.5):
    shape = s.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(sum(widths)), Inches(row_h * len(rows)))
    t = shape.table
    pr = shape._element.graphic.graphicData.tbl.tblPr
    pr.set("bandRow", "0")
    pr.set("firstRow", "0")
    for j, cw in enumerate(widths):
        t.columns[j].width = Inches(cw)
    for i, row in enumerate(rows):
        t.rows[i].height = Inches(row_h)
        for j, val in enumerate(row):
            c = t.cell(i, j)
            c.fill.solid()
            c.fill.fore_color.rgb = INK if i == 0 else (WHITE if i % 2 else GREY_T)
            c.margin_left = c.margin_right = Inches(0.12)
            c.margin_top = c.margin_bottom = Inches(0.04)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            c.text_frame.word_wrap = True
            r = c.text_frame.paragraphs[0].add_run()
            r.text = str(val)
            r.font.name, r.font.size, r.font.bold = BODY, Pt(size), i == 0 or j == 0
            r.font.color.rgb = WHITE if i == 0 else INK
    return t


def stat(s, x, y, w, big, small, color=BLUE, h=1.25):
    card(s, x, y, w, h)
    text(s, x + 0.25, y + 0.12, w - 0.5, 0.65, [big], size=34, color=color, font=HEAD, bold=True)
    text(s, x + 0.25, y + 0.8, w - 0.5, 0.4, [small], size=12, color=MUTED)


def why(s, msg, y=6.22):
    """'Why this scores' strip: ties the slide to a judging criterion."""
    card(s, M, y, W - 2 * M, 0.78, BLUE_T)
    card(s, M, y, 0.09, 0.78, BLUE, MSO_SHAPE.RECTANGLE)
    text(s, M + 0.3, y, 1.7, 0.78, ["Why this scores"], size=13, color=BLUE, bold=True, anchor=MSO_ANCHOR.MIDDLE)
    text(s, M + 2.0, y, W - 2 * M - 2.25, 0.78, [msg], size=13, anchor=MSO_ANCHOR.MIDDLE)
