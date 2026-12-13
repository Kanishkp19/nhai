"""Build the submission deck: ``python docs/deck/build_deck.py`` -> out/DPR_Review_Assistant.pptx.

Illustrations and flowcharts (docs/deck/img) were generated with Google Antigravity.
UI screenshots come from out/deck_shots (git-ignored: they show the confidential sample).
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[2]
IMG, SHOTS, OUT = ROOT / "docs/deck/img", ROOT / "out/deck_shots", ROOT / "out/DPR_Review_Assistant.pptx"
rgb = lambda h: RGBColor.from_string(h)  # noqa: E731
TEAL, MANGO, CORAL, SAGE = rgb("0F4C5C"), rgb("F4A259"), rgb("E4572E"), rgb("8DB580")
INK, MUTED, WHITE, SLATE = rgb("1F2A30"), rgb("5B6B70"), rgb("FFFFFF"), rgb("5B7C8D")
CREAM = Image.open(IMG / "pipeline2.jpg").convert("RGB").getpixel((4, 4))  # match the generated art's background
CREAM_RGB, SAND = RGBColor(*CREAM), rgb("FBEBD0")
HEAD, BODY, W, H, M = "Georgia", "Calibri", 13.333, 7.5, 0.7
SEV = {"Critical": CORAL, "Major": MANGO, "Minor": SAGE, "Advisory": SLATE}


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


def crop_bg(path: Path) -> Path:
    """Trim the flat cream margin around a generated flowchart; returns a PNG in out/deck_shots."""
    from PIL import ImageChops
    im = Image.open(path).convert("RGB")
    box = ImageChops.difference(im, Image.new("RGB", im.size, CREAM)).point(lambda v: 255 if v > 24 else 0).getbbox()
    pad = 14
    im = im.crop((max(box[0] - pad, 0), max(box[1] - pad, 0), min(box[2] + pad, im.width), min(box[3] + pad, im.height)))
    out = OUT.parent / "deck_shots" / f"_{path.stem}.png"
    im.save(out)
    return out


def card(s, x, y, w, h, fill=WHITE, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.08):
    c = s.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    c.fill.solid()
    c.fill.fore_color.rgb = fill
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


def slide(prs, title, n, kicker, note=""):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = CREAM_RGB
    card(s, M, 0.55, 0.9, 0.07, MANGO, MSO_SHAPE.RECTANGLE)
    text(s, M, 0.72, 9, 0.3, [kicker.upper()], size=11, color=CORAL, bold=True)
    text(s, M, 1.02, W - 2 * M, 0.9, [title], size=28, color=TEAL, font=HEAD, bold=True)
    text(s, M, H - 0.45, 8, 0.25, ["DPR Review Assistant  ·  NHAI Hackathon 8.0"], size=10, color=MUTED)
    text(s, W - M - 1, H - 0.45, 1, 0.25, [str(n)], size=10, color=MUTED, align=PP_ALIGN.RIGHT)
    s.notes_slide.notes_text_frame.text = note
    return s


def table(s, x, y, rows, widths, size=12, row_h=0.5, head=TEAL):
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
            c.fill.fore_color.rgb = head if i == 0 else (WHITE if i % 2 else SAND)
            c.margin_left = c.margin_right = Inches(0.12)
            c.margin_top = c.margin_bottom = Inches(0.04)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            c.text_frame.word_wrap = True
            r = c.text_frame.paragraphs[0].add_run()
            r.text = str(val)
            r.font.name, r.font.size, r.font.bold = BODY, Pt(size), i == 0 or j == 0
            r.font.color.rgb = WHITE if i == 0 else INK
    return t


def stat(s, x, y, w, big, small, color=TEAL):
    card(s, x, y, w, 1.25)
    text(s, x + 0.25, y + 0.12, w - 0.5, 0.65, [big], size=34, color=color, font=HEAD, bold=True)
    text(s, x + 0.25, y + 0.8, w - 0.5, 0.4, [small], size=12, color=MUTED)


def s_cover(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    pic(s, IMG / "cover.jpg", 0, 0, w=W, rounded=False)
    card(s, 0.7, 1.2, 6.3, 4.9, TEAL, radius=0.05)
    text(s, 1.2, 1.7, 5.4, 0.3, ["NHAI INNOVATION HACKATHON 8.0"], size=12, color=MANGO, bold=True)
    text(s, 1.2, 2.15, 5.4, 1.8, ["DPR Review Assistant"], size=44, color=WHITE, font=HEAD, bold=True)
    text(s, 1.2, 3.85, 5.3, 1.2, ["A second pair of eyes that reads every page, shows its evidence, and leaves the decision to you."], size=17, color=rgb("DDEBEF"))
    text(s, 1.2, 5.25, 5.4, 0.6, [("Kanishk Pandey", {"bold": True, "color": WHITE, "size": 14}), ("github.com/Kanishkp19/nhai", {"color": MANGO, "size": 12})])
    s.notes_slide.notes_text_frame.text = "Open with the promise: every observation links to its source, and the officer decides."


def s_problem(prs, n):
    s = slide(prs, "Nobody can read 774 pages twice", n, "The problem",
              "Problem paraphrased from the public notice. Counts are from the sample package as ingested.")
    pic(s, IMG / "problem.jpg", M, 2.0, h=4.6)
    x = 6.2
    text(s, x, 2.0, 6.4, 1.6, ["A DPR runs to hundreds of pages across reports, schedules, estimates and maps. "
                                "So review ends up sample-based, and what gets caught depends on who has the time."], size=17)
    stat(s, x, 3.55, 1.95, "774", "pages in the sample")
    stat(s, x + 2.2, 3.55, 1.95, "15", "documents", CORAL)
    stat(s, x + 4.4, 3.55, 1.95, "4", "file formats", SLATE)
    text(s, x, 5.1, 6.4, 1.5, ["Errors that slip through, such as a wrong chainage, a miscounted bridge or a bad total, tend to surface only at the execution stage."], size=15, color=MUTED)


def s_flow(prs, n):
    s = slide(prs, "How it works, in five steps", n, "Architecture",
              "Deterministic first: the AI proposes what to compare, plain Python does the comparing. A finding whose quote cannot be re-found never reaches the officer.")
    p = crop_bg(IMG / "pipeline2.jpg")
    w, h = Image.open(p).size
    ph = 4.1
    pic(s, p, (W - ph * w / h) / 2, 1.95, h=ph, rounded=False)
    text(s, M, 6.25, W - 2 * M, 0.7, ["The AI suggests what to compare. Plain code does the comparing. The officer decides."],
         size=16, color=TEAL, font=HEAD, align=PP_ALIGN.CENTER)


def s_checks(prs, n):
    s = slide(prs, "Seven kinds of mistakes it goes looking for", n, "What it checks",
              "The catalogue is in the README; each family is a validator module.")
    cards = [("Schedule gaps", "Row ends at 30+160, the next starts at 30+360.", "CONT-*", MANGO),
             ("Chainage", "Project ends at 76+200 here, 76+500 there.", "CH-*", CORAL),
             ("Wrong project", "Another highway's name on a slide.", "ID-*", TEAL),
             ("Arithmetic", "Quantity x rate does not equal the amount.", "ARITH-*", SAGE),
             ("Across documents", "Report says 12 bridges, schedule lists 11.", "XDOC-*", SLATE),
             ("Code requirements", "Shoulder 1.5 m, schedule says at least 2.5 m.", "REQ-*", MANGO),
             ("Odd values", "A number 40 times its column's usual size.", "OUT-*, DUP-*", CORAL)]
    cw, ch = 2.85, 2.1
    for i, (t, ex, ids, col) in enumerate(cards):
        x, y = M + (i % 4) * (cw + 0.2), 2.1 + (i // 4) * (ch + 0.25)
        card(s, x, y, cw, ch)
        card(s, x + 0.25, y + 0.25, 0.5, 0.09, col, MSO_SHAPE.RECTANGLE)
        text(s, x + 0.25, y + 0.45, cw - 0.5, 0.4, [t], size=17, color=TEAL, font=HEAD, bold=True)
        text(s, x + 0.25, y + 0.95, cw - 0.5, 0.8, [ex], size=13, color=INK)
        text(s, x + 0.25, y + 1.7, cw - 0.5, 0.3, [ids], size=10, color=MUTED, bold=True)
    card(s, M + 3 * (cw + 0.2), 2.1 + ch + 0.25, cw, ch, TEAL)
    text(s, M + 3 * (cw + 0.2) + 0.25, 2.1 + ch + 0.55, cw - 0.5, 1.5, ["And one more rule: if a quote cannot be found again in the source, the finding is dropped."],
         size=15, color=WHITE, font=HEAD)


def s_rules(prs, n):
    s = slide(prs, "Rules come from the project's own schedules", n, "Learned requirements",
              "Two independent readings of the same pages. Agreement alone does not raise severity; the officer does.")
    p = crop_bg(IMG / "rules2.jpg")
    w, h = Image.open(p).size
    pw = W - 2 * M
    pic(s, p, M, 1.95, w=pw, rounded=False)
    y = 1.95 + pw * h / w + 0.2
    stat(s, M, y, 3.85, "233", "requirements read from the sample")
    stat(s, M + 4.0, y, 3.85, "25", "agreed by both readings", CORAL)
    stat(s, M + 8.0, y, 3.9, "14", "findings held at Advisory until approved", SLATE)


def s_finding(prs, n):
    s = slide(prs, "What you see: the claim, the numbers, the source", n, "The review screen",
              "Screenshot of the Next.js review UI on the sample package.")
    shot = Image.open(SHOTS / "findings.jpg").crop((135, 0, 800, 500))
    p = OUT.parent / "deck_shots" / "_findings.png"
    shot.save(p)
    card(s, M - 0.08, 1.97, 6.7, 5.0, WHITE)
    pic(s, p, M, 2.05, h=4.84)
    for i, (t, d) in enumerate([("Numbers side by side", "Expected, observed and the difference, so you see the gap at a glance."),
                                ("A quote you can trust", "Re-found in the stored page or cell before it is shown."),
                                ("Your decision, on record", "Accept or dismiss with a note. It flows into the exports.")]):
        y = 2.1 + i * 1.5
        c = card(s, 7.75, y, 0.5, 0.5, CORAL, MSO_SHAPE.OVAL)
        text(s, 7.75, y + 0.08, 0.5, 0.3, [str(i + 1)], size=16, color=WHITE, bold=True, align=PP_ALIGN.CENTER)
        text(s, 8.5, y - 0.02, 4.2, 0.4, [t], size=17, color=TEAL, font=HEAD, bold=True)
        text(s, 8.5, y + 0.4, 4.2, 0.9, [d], size=14, color=MUTED)


def s_results(prs, n):
    s = slide(prs, "On the NHAI sample: 115 findings, 2 critical", n, "Results",
              "Checked against stored evidence on 14 Dec 2026. Structure counts are real differences between documents; an engineer decides if each is an error.")
    for i, (k, v) in enumerate([("Critical", 2), ("Major", 26), ("Minor", 68), ("Advisory", 19)]):
        x = M + i * 3.05
        card(s, x, 2.0, 2.85, 1.15, SEV[k])
        text(s, x + 0.25, 2.1, 1.2, 0.9, [str(v)], size=38, color=WHITE, font=HEAD, bold=True, anchor=MSO_ANCHOR.MIDDLE)
        text(s, x + 1.35, 2.1, 1.4, 0.9, [k], size=16, color=WHITE, bold=True, anchor=MSO_ANCHOR.MIDDLE)
    rows = [["Check", "Severity", "What it found"],
            ["Wrong project", "Critical", "Presentation slide 1 names NH-154, not the project highway NH-753B"],
            ["Chainage", "Major", "Project end 172+898 here, 172+900 in other documents"],
            ["Curve data", "Major", "One 80 km/h row lists 360 m minimum radius; 58 of 59 others say 230 m"],
            ["Arithmetic", "Major", "Estimate shows 8.00 where quantity x rate gives 10.00"],
            ["Error cells", "Minor", "38 sheets with #REF! or #N/A cells"],
            ["Structure counts", "Major", "7 counts differ between the DPR table and the estimate; for engineer judgement"]]
    table(s, M, 3.4, rows, [1.9, 1.2, 8.8], size=12, row_h=0.47)


def s_accuracy(prs, n):
    s = slide(prs, "How accurate is it? Here is the honest answer", n, "Evidence",
              "Be upfront: on a project it had not seen, it found roughly two thirds to three quarters of the planted errors before fixes.")
    text(s, M, 2.0, 5.2, 0.4, ["12 errors we planted in the real package"], size=16, color=TEAL, font=HEAD, bold=True)
    table(s, M, 2.5, [["Measure", "Result"], ["Found", "8 of 12"], ["False alarms", "0"], ["Precision", "1.00"], ["Recall", "0.67"]], [2.7, 1.8], size=13, row_h=0.46)
    text(s, M, 4.95, 4.7, 1.8, ["The four misses are length edits in one schedule PDF, where our test injector breaks the table. "
                                  "Twelve seeds make this a regression check, not a benchmark."], size=13, color=MUTED)
    text(s, 6.2, 2.0, 6.4, 0.4, ["Four invented projects, planted errors found"], size=16, color=TEAL, font=HEAD, bold=True)
    rows = [["Project", "AI, first run", "AI, latest", "No AI"], ["NH-927", "10/12", "12/12", "9/12"], ["NH-611", "6/9", "9/9", "5/9"],
            ["NH-731", "7/10", "10/10", "6/10"], ["NH-48B, never tuned", "8/8", "8/8", "4/8"]]
    table(s, 6.2, 2.5, rows, [2.5, 1.35, 1.25, 1.25], size=13, row_h=0.46)
    card(s, 6.2, 4.95, 6.35, 1.75, WHITE)
    text(s, 6.45, 5.1, 5.9, 1.5, ["Without the AI stages we caught 24 of 39 (62%), re-run on 14 Dec. The AI scores were recorded earlier with Gemini; "
                                   "the free quota was spent, so we could not repeat them that day. The AI adds prose counts and rule-versus-data checks."], size=13, color=INK)


def s_scale(prs, n):
    s = slide(prs, "Built to be adopted, not just demonstrated", n, "Scalability and sustainability",
              "Sustainability is the officer loop: approvals persist and carry to the next project.")
    items = [("A new DPR", "Point it at a folder. Approved rules are reused automatically.", TEAL),
             ("Cost", "Python, SQLite and a web UI on one laptop. AI runs on free tiers behind a cache.", CORAL),
             ("No internet", "The core checks run offline. An optional local model can stand in for the cloud.", MANGO),
             ("Always current", "Rules come from the project's own schedules and an officer's approval, not from code changes.", SAGE),
             ("Easy to extend", "A new check is one function plus one line in a severity policy file.", SLATE),
             ("Accountable", "Every decision and note is stored and printed in the XLSX, HTML and PDF reports.", TEAL)]
    for i, (t, d, col) in enumerate(items):
        x, y = M + (i % 3) * 4.05, 2.1 + (i // 3) * 2.3
        card(s, x, y, 3.85, 2.05)
        card(s, x, y, 0.12, 2.05, col, MSO_SHAPE.RECTANGLE)
        text(s, x + 0.4, y + 0.25, 3.2, 0.4, [t], size=18, color=TEAL, font=HEAD, bold=True)
        text(s, x + 0.4, y + 0.8, 3.2, 1.2, [d], size=13.5, color=MUTED)


def s_road(prs, n):
    s = slide(prs, "Where it stands today, and the road ahead", n, "Limitations and roadmap", "From docs/technical.md.")
    pic(s, IMG / "road.jpg", M, 2.0, w=5.6)
    card(s, 6.6, 2.0, 2.9, 4.75)
    text(s, 6.85, 2.2, 2.4, 0.4, ["Today"], size=18, color=CORAL, font=HEAD, bold=True)
    text(s, 6.85, 2.75, 2.45, 4.0, ["Reads text, not drawing geometry", "OCR text can be noisy", "Rule checks need an officer's approval",
                                    "About 65 to 70% on a brand-new project before tuning", "Free AI quotas limit big runs"], size=12.5, color=INK)
    card(s, 9.7, 2.0, 2.95, 4.75, TEAL)
    text(s, 9.95, 2.2, 2.5, 0.4, ["Next"], size=18, color=MANGO, font=HEAD, bold=True)
    text(s, 9.95, 2.75, 2.5, 4.0, ["Parse drawings and GADs", "A versioned IRC and MoRTH library", "Solve chainage equations",
                                   "Better borderless-table models", "Multi-officer audit trail", "PMIS link and on-premise models"], size=12.5, color=WHITE)


def s_box(prs, n):
    s = slide(prs, "What is in the box", n, "Submission", "Maps one-to-one to the five deliverables in the public notice.")
    rows = [["Required", "Where to find it"], ["1. Concept note", "docs/concept_note.md"],
            ["2. Working prototype", "python -m dpr.api, then cd web && npm run dev. Script: docs/demo_script.md"],
            ["3. Sample outputs with evidence", "docs/sample_outputs/ (XLSX, HTML and PDF for an invented project)"],
            ["4. Technical documentation", "docs/technical.md, accuracy_summary.md, generalisation_test.md"],
            ["5. Source code", "github.com/Kanishkp19/nhai, with README"]]
    table(s, M, 2.0, rows, [3.6, 8.3], size=13.5, row_h=0.56)
    card(s, M, 5.65, W - 2 * M, 1.0, TEAL)
    text(s, M + 0.35, 5.8, W - 2 * M - 0.7, 0.8, ["Every finding is a suggestion for the reviewing officer. The NHAI sample is not in the repository, "
                                                   "and outputs built from it are for NHAI only."], size=14, color=WHITE, anchor=MSO_ANCHOR.MIDDLE)


def main() -> None:
    """Assemble and save the deck."""
    prs = Presentation()
    prs.slide_width = Inches(W)
    prs.slide_height = Inches(H)
    s_cover(prs)
    for n, fn in enumerate([s_problem, s_flow, s_checks, s_rules, s_finding, s_results, s_accuracy, s_scale, s_road, s_box], 2):
        fn(prs, n)
    OUT.parent.mkdir(exist_ok=True)
    prs.save(OUT)
    print(OUT)


if __name__ == "__main__":
    main()
