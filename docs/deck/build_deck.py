"""Build the submission deck: ``python docs/deck/build_deck.py`` -> out/DPR_Review_Assistant.pptx.

Flowcharts come from docs/deck/img; UI screenshots come from out/deck_shots (git-ignored: they show the confidential sample).
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageChops
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[2]
IMG, SHOTS, OUT = ROOT / "docs/deck/img", ROOT / "out/deck_shots", ROOT / "out/DPR_Review_Assistant.pptx"
NAVY, SAFFRON, PAPER = RGBColor(0x10, 0x25, 0x3D), RGBColor(0xD9, 0x8A, 0x1C), RGBColor(0xF4, 0xF3, 0xEE)
INK, MUTED, LINE, WHITE = RGBColor(0x16, 0x21, 0x2C), RGBColor(0x5D, 0x68, 0x74), RGBColor(0xDE, 0xDB, 0xD2), RGBColor(255, 255, 255)
FONT, W, H = "Calibri", 13.333, 7.5
MARGIN = 0.6
SHOT_CROP_LEFT_PX = 135  # drop the dev sidebar from UI screenshots


def trimmed(path: Path, left: int = 0) -> Path:
    """Crop white margins (and `left` px) off an image; returns the cropped copy."""
    im = Image.open(path).convert("RGB")
    im = im.crop((left, 0, im.width, im.height))
    box = ImageChops.difference(im, Image.new("RGB", im.size, (255, 255, 255))).getbbox()
    if box and left == 0:
        pad = 12
        im = im.crop((max(box[0] - pad, 0), max(box[1] - pad, 0), min(box[2] + pad, im.width), min(box[3] + pad, im.height)))
    out = OUT.parent / "deck_shots" / f"_{path.stem}.png"
    im.save(out)
    return out


def text(slide, x, y, w, h, paras, size=16, color=INK, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, space=6):
    """Add a text box; `paras` is a list of str or (str, {opts})."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap, tf.vertical_anchor = True, anchor
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, p in enumerate(paras):
        t, o = (p, {}) if isinstance(p, str) else p
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.alignment, para.space_after = align, Pt(o.get("space", space))
        r = para.add_run()
        r.text = t
        r.font.name, r.font.size = FONT, Pt(o.get("size", size))
        r.font.bold, r.font.color.rgb = o.get("bold", bold), o.get("color", color)
    return tb


def base(prs, title, n, kicker=None):
    """A content slide: kicker, title, rule, footer."""
    s = prs.slides.add_slide(prs.slide_layouts[6])
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = WHITE
    if kicker:
        text(s, MARGIN, 0.42, 8, 0.3, [kicker.upper()], size=11, color=SAFFRON, bold=True)
    text(s, MARGIN, 0.7, W - 2 * MARGIN, 0.7, [title], size=28, color=NAVY, bold=True)
    rule = s.shapes.add_shape(1, Inches(MARGIN), Inches(1.45), Inches(W - 2 * MARGIN), Pt(1))
    rule.fill.solid(), rule.line.fill.background()
    rule.fill.fore_color.rgb = LINE
    text(s, MARGIN, H - 0.45, 8, 0.25, ["DPR Review Assistant  ·  NHAI Hackathon 8.0"], size=10, color=MUTED)
    text(s, W - MARGIN - 1, H - 0.45, 1, 0.25, [str(n)], size=10, color=MUTED, align=PP_ALIGN.RIGHT)
    return s


def table(slide, x, y, w, rows, widths, size=12, row_h=0.36, header=True):
    """Styled table: navy header, light banding, no gridlines noise."""
    shape = slide.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(w), Inches(row_h * len(rows)))
    tbl = shape.table
    tblPr = shape._element.graphic.graphicData.tbl.tblPr
    tblPr.set("bandRow", "0"), tblPr.set("firstRow", "0")
    for j, cw in enumerate(widths):
        tbl.columns[j].width = Inches(cw)
    for i, row in enumerate(rows):
        tbl.rows[i].height = Inches(row_h)
        for j, val in enumerate(row):
            c = tbl.cell(i, j)
            c.fill.solid()
            head = header and i == 0
            c.fill.fore_color.rgb = NAVY if head else (PAPER if i % 2 == 0 else WHITE)
            c.margin_left = c.margin_right = Inches(0.1)
            c.margin_top = c.margin_bottom = Inches(0.04)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            tf = c.text_frame
            tf.word_wrap = True
            r = tf.paragraphs[0].add_run()
            r.text = str(val)
            r.font.name, r.font.size = FONT, Pt(size)
            r.font.bold = head or j == 0
            r.font.color.rgb = WHITE if head else INK
    return tbl


def picture(slide, path, x, y, w=None, h=None):
    return slide.shapes.add_picture(str(path), Inches(x), Inches(y), width=Inches(w) if w else None, height=Inches(h) if h else None)


def notes(slide, txt):
    slide.notes_slide.notes_text_frame.text = txt


def title_slide(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = NAVY
    text(s, 0.9, 1.6, 8, 0.3, ["NHAI INNOVATION HACKATHON 8.0  ·  DPR REVIEW"], size=12, color=SAFFRON, bold=True)
    text(s, 0.9, 2.1, 11, 1.6, ["DPR Review Assistant"], size=54, color=WHITE, bold=True)
    text(s, 0.9, 3.4, 10.5, 1.2, ["Evidence-linked cross-checking of Detailed Project Reports, "
                                  "so the reviewing officer starts from a checked list, not a blank page."], size=22, color=RGBColor(0xC9, 0xD3, 0xDE))
    text(s, 0.9, 5.6, 8, 0.8, [("Kanishk Pandey", {"size": 16, "color": WHITE, "bold": True}),
                                ("github.com/Kanishkp19/nhai", {"size": 13, "color": RGBColor(0xC9, 0xD3, 0xDE)})])
    text(s, 0.9, 6.7, 11.5, 0.3, ["All findings are machine-generated and marked FOR OFFICER REVIEW."], size=11, color=SAFFRON)
    notes(s, "Open with the one-line promise: every observation links to its source, and the officer decides.")


def slide_problem(prs, n):
    s = base(prs, "A DPR is too large to check by hand, so review is sampled", n, "The problem")
    pts = [("Volume.", "The sample package alone is 15 documents and 774 pages across PDF, Excel, PowerPoint and KMZ."),
           ("Sampling.", "Review is sample-based; quantities and estimates are checked arithmetically on a few rows."),
           ("Consistency.", "Observations depend on the reviewer's experience and workload."),
           ("Compliance.", "IRC, MoRTH and circular requirements are checked manually against an evolving body of references."),
           ("Late discovery.", "Errors and duplicated items often surface only at the execution stage.")]
    text(s, MARGIN, 1.8, 7.4, 4.8, [(f"{a} {b}", {"space": 14}) for a, b in pts], size=17)
    for i, (big, small) in enumerate([("774", "pages in the sample package"), ("15", "documents, four file formats"), ("0", "findings the tool may approve on its own")]):
        y = 1.9 + i * 1.65
        box = s.shapes.add_shape(1, Inches(8.5), Inches(y), Inches(4.2), Inches(1.4))
        box.fill.solid(), box.line.fill.background()
        box.fill.fore_color.rgb = PAPER
        text(s, 8.75, y + 0.18, 3.8, 0.7, [big], size=36, color=NAVY, bold=True)
        text(s, 8.75, y + 0.9, 3.8, 0.4, [small], size=13, color=MUTED)
    notes(s, "Problem statement paraphrased from the public notice. Page and document counts are from the sample package as ingested.")


def slide_approach(prs, n):
    s = base(prs, "Three design rules, and the seven families of checks they drive", n, "Approach")
    rules = [("No hard-coded road rules.", "Requirements are read from the project's own documents; two independent passes must agree and an officer approves."),
             ("The maths is plain code.", "Sums, quantity x rate, chainage gaps and comparisons are Python. The AI only proposes what to compare."),
             ("Every finding is grounded.", "Each quote is re-found in the stored page or cell. If it cannot be re-verified, the finding is dropped.")]
    paras = [q for a, b in rules for q in ((a, {"bold": True, "color": NAVY, "space": 2}), (b, {"space": 16, "color": MUTED}))]
    text(s, MARGIN, 1.8, 4.3, 5, paras, size=14)
    rows = [["Family", "Check ids", "Example"],
            ["Schedule continuity", "CONT-GAP, -OVERLAP, -LEN, -TOTAL", "Row ends 30+160, next starts 30+360"],
            ["Chainage", "CH-EXTENT, -SYSTEMS, -BASE, -KML-STEP", "End 76+200 in one document, 76+500 in another"],
            ["Identity", "ID-NH, ID-LENGTH, ID-SEGMENT", "Another highway's title on a slide"],
            ["Arithmetic", "ARITH-QxR, -TOTAL, -SUM, -ERR", "Amount differs from quantity x rate; #REF! cells"],
            ["Cross-document", "XDOC-COUNT, XDOC-VALUE", "Report counts 12 bridges, schedule lists 11"],
            ["Learned requirements", "REQ-CHECK, -TABLE, -STRETCH, -CODE-REF", "Shoulder 1.5 m, schedule says not less than 2.5 m"],
            ["Outliers and hygiene", "OUT-COL, DUP-ITEM, COMP-*", "A value 40x the column's typical value"]]
    table(s, 5.2, 1.8, 7.5, rows, [1.75, 2.75, 3.0], size=11, row_h=0.62)
    notes(s, "The table is the check catalogue from the README. Each family maps to a validator module.")


def slide_image(prs, n, kicker, title, img, caption, note, left=0.0):
    s = base(prs, title, n, kicker)
    p = trimmed(IMG / img)
    im = Image.open(p)
    w = W - 2 * MARGIN
    h = w * im.height / im.width
    if h > 3.9:
        h, w = 3.9, 3.9 * im.width / im.height
    picture(s, p, (W - w) / 2, 1.75, w=w, h=h)
    text(s, MARGIN, 1.75 + h + 0.25, W - 2 * MARGIN, 1.0, caption, size=14, color=MUTED)
    notes(s, note)


def slide_finding(prs, n):
    s = base(prs, "What the officer sees: a claim, its numbers and its source", n, "Output")
    p = trimmed(SHOTS / "findings.jpg", SHOT_CROP_LEFT_PX)
    picture(s, p, MARGIN, 1.75, h=4.95)
    rows = [["Field", "Content"], ["Check, severity", "ARITH-QxR, Major"], ["Expected / observed", "10.00 / 8.00"],
            ["Evidence", "Cost Estimate (R4), sheet ABS Light, cell A6, verbatim cells"], ["Quote status", "Re-verified against stored text"],
            ["Suggested action", "Correct the amount or the rate and re-total"], ["Officer", "Accept or dismiss, with a note"], ["Banner", "FOR OFFICER REVIEW"]]
    table(s, 7.45, 1.75, 5.3, rows, [1.6, 3.7], size=11, row_h=0.5)
    text(s, 7.45, 6.0, 5.3, 0.8, ["Filters by severity, category and status. j and k move through the list."], size=12, color=MUTED)
    notes(s, "Screenshot of the Next.js review UI on the NHAI sample package. Every finding has the same fields.")


def slide_results(prs, n):
    s = base(prs, "On the NHAI sample package: 115 observations, 2 Critical", n, "Results")
    rows = [["Severity", "Count"], ["Critical", "2"], ["Major", "26"], ["Minor", "68"], ["Advisory", "19"]]
    table(s, MARGIN, 1.8, 2.6, rows, [1.6, 1.0], size=13, row_h=0.46)
    text(s, MARGIN, 4.35, 2.8, 1.5, ["Advisory fell from 165 to 19 once generic rules had to match the right element. "
                                      "All 14 rule-based findings are Advisory until an officer approves the rule."], size=12, color=MUTED)
    ex = [["Check", "Severity", "What it found"],
          ["ID-NH", "Critical", "Presentation slide 1 cites NH-154 instead of the project highway NH-753B"],
          ["CH-EXTENT, ID-LENGTH", "Major", "Project end chainage 172+898 against 172+900 in other documents"],
          ["CURVE-SPEED", "Major", "Curve data: one 80 km/h row has minimum radius 360 m, 58 of 59 others 230 m"],
          ["ARITH-QxR", "Major", "Estimate amount 8.00 where quantity x rate gives 10.00"],
          ["ARITH-ERR", "Minor", "38 sheets with #REF! or #N/A cells, e.g. 44 cells on one sheet"],
          ["XDOC-COUNT", "Major", "7 structure counts differ between the DPR table and the estimate; for engineer judgement"]]
    table(s, 3.9, 1.8, 8.85, ex, [2.0, 0.95, 5.9], size=12, row_h=0.62)
    notes(s, "All rows were checked against stored evidence on 14 Dec 2026. The structure-count findings are real differences between "
             "documents; whether each is an error needs an engineer, because the estimate may count only new structures.")


def slide_accuracy(prs, n):
    s = base(prs, "Accuracy, measured and caveated", n, "Evidence")
    text(s, MARGIN, 1.75, 5.6, 0.3, ["Seeded errors in the NHAI sample (12 injected)"], size=14, color=NAVY, bold=True)
    rows = [["Measure", "Value"], ["Found", "8 of 12"], ["False positives", "0"], ["Precision", "1.00"], ["Recall", "0.67"]]
    table(s, MARGIN, 2.2, 3.6, rows, [2.2, 1.4], size=13, row_h=0.44)
    text(s, MARGIN, 4.55, 5.6, 1.9, ["The four misses are length edits in the TCS schedule PDF; the injector rewrites that table and splits its columns. "
                                      "Twelve self-authored seeds make this a regression test, not a benchmark."], size=12, color=MUTED)
    text(s, 6.9, 1.75, 5.8, 0.3, ["Four invented projects, planted errors found"], size=14, color=NAVY, bold=True)
    rows = [["Project", "AI on, first run", "AI on, latest", "Deterministic only"],
            ["NH-927", "10/12", "12/12", "9/12"], ["NH-611", "6/9", "9/9", "5/9"],
            ["NH-731", "7/10", "10/10", "6/10"], ["NH-48B (never tuned)", "8/8", "8/8", "4/8"]]
    table(s, 6.9, 2.2, 5.85, rows, [2.15, 1.3, 1.1, 1.3], size=12, row_h=0.44)
    text(s, 6.9, 4.55, 5.85, 1.9, ["Deterministic column re-run on 14 Dec: 24 of 39 planted errors (62%). "
                                    "AI-on scores were recorded earlier with Gemini and could not be reproduced on 14 Dec (free-tier quota spent). "
                                    "The misses without AI are prose counts, column-name mapping and rule-versus-data checks."], size=12, color=MUTED)
    notes(s, "Be upfront: the tool found roughly two thirds to three quarters of planted errors on a project it had not seen before fixes.")


def slide_scale(prs, n):
    s = base(prs, "Scalability and sustainability", n, "Fit for NHAI")
    rows = [["Question", "Answer"],
            ["A new DPR?", "Point the pipeline at a folder. Approved rules are reused by clause hash."],
            ["Run time", "About 1 to 2 minutes on ingested documents; first ingest of scanned pages takes tens of minutes."],
            ["Cost", "SQLite, Python and a Next.js UI on a laptop. AI stages use free tiers behind a disk cache."],
            ["No network?", "The deterministic checks run offline; an optional local model (Ollama) can stand in for the cloud."],
            ["Keeping rules current", "Learned from the project's own schedules and approved by an officer; no code change per code revision."],
            ["Adding a check", "One validator function and one line of severity policy in config/severity_policy.json."],
            ["Audit trail", "Every officer decision and note is stored with the finding and appears in the exports."]]
    table(s, MARGIN, 1.8, W - 2 * MARGIN, rows, [2.4, 9.7], size=13, row_h=0.6)
    notes(s, "Sustainability is the officer loop: approvals persist and carry to the next project.")


def slide_roadmap(prs, n):
    s = base(prs, "Limitations today, and where it goes next", n, "Honest scope")
    text(s, MARGIN, 1.8, 5.8, 0.3, ["Limitations"], size=15, color=NAVY, bold=True)
    lim = ["Drawings are read from their text layer only, not geometry.",
           "OCR text is noisy; OCR-only findings are capped at Advisory.",
           "Rule-based checks need an officer's approval before they can exceed Advisory.",
           "A new project scored about 65 to 70% on first run before tuning.",
           "Structure-count findings need engineering judgement.",
           "Free-tier AI quotas limit large AI-assisted runs."]
    text(s, MARGIN, 2.25, 5.8, 4.5, lim, size=14, space=10)
    text(s, 7.0, 1.8, 5.7, 0.3, ["Roadmap"], size=15, color=NAVY, bold=True)
    road = ["Vector parsing of drawings and GADs.", "A versioned IRC and MoRTH code library.", "A chainage-equation solver for multi-system alignments.",
            "Table-structure models for borderless tables.", "Multi-officer review and audit trail.", "PMIS integration and on-premise language models."]
    text(s, 7.0, 2.25, 5.7, 4.5, road, size=14, space=10)
    notes(s, "From docs/technical.md.")


def slide_submission(prs, n):
    s = base(prs, "Submission contents", n, "Deliverables")
    rows = [["Required item", "Where it is"],
            ["1. Concept note", "docs/concept_note.md"],
            ["2. Working prototype demonstration", "python -m dpr.api and cd web && npm run dev; script in docs/demo_script.md"],
            ["3. Sample outputs with evidence", "docs/sample_outputs/ (XLSX, HTML, PDF for an invented project, NH-48B)"],
            ["4. Technical documentation", "docs/technical.md, accuracy_summary.md, generalisation_test.md"],
            ["5. Source code", "github.com/Kanishkp19/nhai, with README"]]
    table(s, MARGIN, 1.8, W - 2 * MARGIN, rows, [3.7, 8.4], size=13, row_h=0.6)
    text(s, MARGIN, 5.75, W - 2 * MARGIN, 0.9, ["The NHAI sample material is not in the repository. Outputs built from it contain that material and are for NHAI only."], size=12, color=MUTED)
    notes(s, "Maps one-to-one to the five deliverables in the public notice.")


def main() -> None:
    """Assemble and save the deck."""
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(W), Inches(H)
    title_slide(prs)
    slide_problem(prs, 2)
    slide_approach(prs, 3)
    slide_image(prs, 4, "Architecture", "From documents to findings: the pipeline", "pipeline.jpg",
                [("Deterministic first: the AI proposes what to compare, Python does the comparing. A finding whose quote cannot be "
                  "re-found in the source never reaches the officer.", {})],
                "The grounding gate is the key control. Dropped items are logged, not shown.")
    slide_image(prs, 5, "Requirements", "Rules are learned from the project's own schedules", "rules.jpg",
                [("On the sample package: 233 requirements extracted, 25 verified by two-pass agreement, 222 distinct after removing duplicates. "
                  "Until approved, findings that rely on a rule stay at Advisory.", {})],
                "Two independent passes read the same pages in different orders. Agreement alone does not raise severity; the officer does.")
    slide_finding(prs, 6)
    slide_results(prs, 7)
    slide_accuracy(prs, 8)
    slide_scale(prs, 9)
    slide_roadmap(prs, 10)
    slide_submission(prs, 11)
    OUT.parent.mkdir(exist_ok=True)
    prs.save(OUT)
    print(OUT)


if __name__ == "__main__":
    main()
