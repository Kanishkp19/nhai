"""Build the submission deck: ``python docs/deck/build_deck.py`` -> out/DPR_Review_Assistant.pptx.

Illustrations and flowcharts (docs/deck/img) were generated with Google Antigravity.
UI screenshots come from out/deck_shots (git-ignored: they show the confidential sample).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _lib import *  # noqa: E402,F403
from pptx import Presentation  # noqa: E402
from pptx.chart.data import CategoryChartData  # noqa: E402
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION  # noqa: E402


def s_cover(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = BG
    text(s, M, 0.55, 8, 0.3, ["NHAI INNOVATION HACKATHON 8.0  ·  DPR REVIEW"], size=12, color=BLUE, bold=True)
    text(s, M, 0.95, 8.4, 1.0, ["DPR Review Assistant"], size=44, color=INK, bold=True)
    text(s, M, 1.85, 8.2, 0.9, ["Reads a 774-page project report, finds what does not add up, and shows its proof for every finding."], size=18, color=MUTED)
    stats = [("774", "pages read across 15 documents and 4 file formats"), ("6,113", "facts extracted, each tied to a page or cell"),
             ("115", "findings on the real NHAI sample, 2 of them critical"), ("402 / 402", "evidence quotes re-verified against the source"),
             ("0", "false alarms in the seeded-error test (8 of 12 found)"), ("20", "automated checks, 38 tests passing")]
    for i, (big, small) in enumerate(stats):
        x, y = M + (i % 3) * 2.75, 3.0 + (i // 3) * 1.75
        card(s, x, y, 2.6, 1.55)
        text(s, x + 0.2, y + 0.15, 2.2, 0.6, [big], size=30, color=BLUE if i % 2 == 0 else SAGE, bold=True)
        text(s, x + 0.2, y + 0.82, 2.2, 0.7, [small], size=12, color=MUTED)
    pic(s, IMG / "hero.jpg", 9.0, 0.55, h=5.75, rounded=False)
    card(s, M, 6.55, W - 2 * M, 0.5, BLUE_T)
    text(s, M + 0.25, 6.55, W - 2 * M - 0.5, 0.5, ["Judged on: Innovation 30  ·  Feasibility 30  ·  Scalability and sustainability 20  ·  Presentation and documentation 20. Each slide names its criterion."],
         size=12, color=BLUE, bold=True, anchor=MSO_ANCHOR.MIDDLE)
    s.notes_slide.notes_text_frame.text = ("Open with numbers. All figures are from the stored run on the NHAI sample (run-a38ecacd) and the 14 Dec re-runs. "
                                           "The seeded test found 8 of 12 with no false alarms.")


def s_problem(prs, n):
    s = slide(prs, "A DPR is too big to check by hand", n, "The problem", "FEASIBILITY  ·  30 MARKS",
              "Problem and the five asked areas are paraphrased from the public notice. Drawings and GADs are read from their text layer today.")
    pts = [("Sample-based", "Hundreds of pages per package, so review cannot be exhaustive."), ("Experience-dependent", "What gets caught varies with the reviewer's workload."),
           ("Manual compliance", "IRC, MoRTH and circulars checked by hand against evolving references."), ("Late discovery", "Duplicates and arithmetic errors often surface only at execution.")]
    for i, (t, d) in enumerate(pts):
        y = 1.95 + i * 1.05
        card(s, M, y, 4.6, 0.92)
        card(s, M, y, 0.09, 0.92, BLUE if i % 2 == 0 else SAGE, MSO_SHAPE.RECTANGLE)
        text(s, M + 0.3, y + 0.1, 4.2, 0.3, [t], size=14, bold=True)
        text(s, M + 0.3, y + 0.42, 4.2, 0.5, [d], size=12, color=MUTED)
    text(s, 5.7, 1.95, 7, 0.3, ["The five areas NHAI asked for, and what we ship"], size=14, bold=True)
    rows = [["Asked for", "What we built", "Status"],
            ["i. Information extraction", "6,113 facts from text, tables, sheets, slides, maps", "Built"],
            ["ii. Technical validation", "Requirements learned from schedules, applied to tables and curves", "Built"],
            ["iii. Schedule validation", "Chainage continuity, lengths, totals, cross-document values", "Built"],
            ["iv. Completeness and consistency", "Gaps, duplicates, numbering, counts across documents", "Built"],
            ["v. Review observations", "Evidence, severity, action, officer decision, 3 export formats", "Built"]]
    table(s, 5.7, 2.35, rows, [2.45, 3.85, 0.7], size=11, row_h=0.62)
    why(s, "The notice asks for reliability and explainability over a chatbot. We cover all five areas on text, tables and schedules; drawings are next (slide 9).")


def s_solution(prs, n):
    s = slide(prs, "Four ideas that make a finding trustworthy", n, "The solution", "INNOVATION  ·  30 MARKS",
              "The five steps are the whole product; the four cards are what is new about it.")
    steps = [("1", "Read", "PDF, Excel, slides, maps, scans"), ("2", "Extract", "values with page and cell"), ("3", "Check", "20 checks, plain code"),
             ("4", "Prove", "quote found again in source"), ("5", "Review", "officer accepts or dismisses")]
    for i, (num, t, d) in enumerate(steps):
        x = M + i * 2.42
        card(s, x, 1.95, 2.2, 1.15)
        text(s, x + 0.2, 2.02, 0.5, 0.5, [num], size=22, color=BLUE, bold=True)
        text(s, x + 0.65, 2.08, 1.5, 0.4, [t], size=16, bold=True)
        text(s, x + 0.2, 2.6, 1.9, 0.5, [d], size=11, color=MUTED)
        if i < 4:
            text(s, x + 2.2, 2.3, 0.22, 0.4, [">"], size=18, color=MUTED, bold=True, align=PP_ALIGN.CENTER)
    cards = [("Rules learned from your documents", "No road rules in the code. Two independent readings of the schedules must agree; an officer approves.", "233 read · 25 agreed", BLUE),
             ("A grounding gate", "Every quote is searched for again in the stored page or cell. If it is not there, the finding is dropped.", "402 of 402 verified", SAGE),
             ("Maths is plain code", "The AI proposes what to compare; Python compares. 79% of facts need no AI at all.", "4,803 of 6,113 facts", BLUE),
             ("Officer in the loop", "An unapproved rule can never raise a finding above Advisory. Every decision is stored.", "14 of 14 capped", SAGE)]
    for i, (t, d, f, col) in enumerate(cards):
        x = M + i * 3.04
        card(s, x, 3.4, 2.85, 2.65)
        card(s, x, 3.4, 2.85, 0.09, col, MSO_SHAPE.RECTANGLE)
        text(s, x + 0.22, 3.65, 2.4, 0.7, [t], size=15, bold=True)
        text(s, x + 0.22, 4.4, 2.4, 1.0, [d], size=11.5, color=MUTED)
        text(s, x + 0.22, 5.55, 2.4, 0.4, [f], size=13, color=col, bold=True)
    why(s, "Judges asked for explainability over a general chatbot. Each idea removes one way an automated finding could mislead an officer.")


def box(s, x, y, w, h, title, sub, fill=WHITE, tcol=INK, scol=MUTED):
    card(s, x, y, w, h, fill)
    text(s, x + 0.15, y + 0.12, w - 0.3, 0.35, [title], size=14, color=tcol, bold=True)
    text(s, x + 0.15, y + 0.5, w - 0.3, h - 0.55, [sub], size=11, color=scol)


def s_arch(prs, n):
    s = slide(prs, "Architecture: boring parts, assembled carefully", n, "Architecture", "FEASIBILITY  ·  30 MARKS",
              "Validators are pure functions: check(store) returns issues. The pipeline isolates each so one failure never stops a run.")
    cols = [("Ingest", "PyMuPDF, pdfplumber, openpyxl, python-pptx, KMZ. OCR + Docling for scans"), ("Store", "SQLite with FTS5. 8 tables: pages, tables, facts, rules, findings, evidence"),
            ("Extract", "Callouts, tables, identity lines. Optional AI: LangExtract, DSPy"), ("Validate", "20 checks as pure functions. Learned rules applied row by row"),
            ("Ground + rank", "Quote re-found in source. Severity from a policy file"), ("Review", "Python API, Next.js 16 UI, XLSX, HTML and PDF reports")]
    bw = 1.9
    for i, (t, d) in enumerate(cols):
        x = M + i * (bw + 0.1)
        box(s, x, 2.0, bw, 2.2, t, d, BLUE if i == 4 else WHITE, WHITE if i == 4 else INK, BLUE_T if i == 4 else MUTED)
    card(s, M, 4.4, 5.9, 1.55, SAGE_T)
    text(s, M + 0.25, 4.5, 5.4, 0.3, ["AI layer (optional, behind a cache)"], size=14, bold=True)
    text(s, M + 0.25, 4.88, 5.4, 1.0, ["Gemini or Groq over REST, or a local Ollama model. Disk cache, rate limiter, JSON guard and a numbers-supported wording check. "
                                         "With no key at all, the deterministic path runs end to end."], size=12)
    card(s, 6.8, 4.4, 5.83, 1.55, BLUE_T)
    text(s, 7.05, 4.5, 5.4, 0.3, ["Engineering facts"], size=14, bold=True)
    text(s, 7.05, 4.88, 5.4, 1.0, ["About 5,700 lines of Python, 20 validators, 31 unit and 7 integration tests. Config in one settings file and one severity policy file. Runs on a laptop."], size=12)
    why(s, "Standard, free components on one machine, each stage testable alone. That is what makes it deployable in an NHAI office, not just demonstrable.")


def s_data(prs, n):
    s = slide(prs, "Data: every fact keeps its address", n, "Data handled", "FEASIBILITY  ·  30 MARKS",
              "Counts from out/dpr.sqlite. Pages by source: 650 native text, 85 spreadsheet sheets, 39 slides.")
    steps = [("15", "documents"), ("774", "pages"), ("501", "tables"), ("6,113", "facts"), ("233", "requirements"), ("115", "findings")]
    for i, (big, lab) in enumerate(steps):
        x = M + i * 2.0
        card(s, x, 1.95, 1.85, 1.3, INK if i == 5 else WHITE)
        text(s, x + 0.2, 2.05, 1.5, 0.6, [big], size=28, color=WHITE if i == 5 else BLUE, bold=True)
        text(s, x + 0.2, 2.75, 1.5, 0.4, [lab], size=13, color=BLUE_T if i == 5 else MUTED)
    text(s, M, 3.55, 6, 0.3, ["Where the 6,113 facts come from"], size=14, bold=True)
    parts = [("Key-value callouts", 2134, BLUE), ("Table cells", 1983, INK), ("AI reading", 1310, SAGE), ("Identity lines", 686, SLATE)]
    x, total, bw = M, 6113, W - 2 * M
    for name, v, col in parts:
        w = bw * v / total
        card(s, x, 3.95, w - 0.04, 0.5, col, MSO_SHAPE.RECTANGLE)
        text(s, x + 0.1, 3.95, w - 0.2, 0.5, [f"{v / total:.0%}"], size=13, color=WHITE, bold=True, anchor=MSO_ANCHOR.MIDDLE)
        text(s, x, 4.5, w - 0.1, 0.4, [f"{name} ({v:,})"], size=11, color=MUTED)
        x += w
    rows = [["Format", "Files", "How it is read", "Address kept"],
            ["PDF", "11", "Native text; tables rebuilt; OCR for scans (Advisory only)", "Document, page, table"],
            ["Excel", "2", "Values and formulas recomputed; error cells found", "Sheet and cell"],
            ["PowerPoint, KMZ", "2", "Slide text in reading order; placemarks by chainage", "Slide, placemark"]]
    table(s, M, 4.92, rows, [2.0, 0.8, 6.3, 2.8], size=11, row_h=0.3)
    why(s, "It handles the formats NHAI actually sends and never loses where a number came from, which is what makes each observation checkable.")


def bar_chart(s, x, y, w, h, cats, series, colors, horizontal=True, legend=False, fmt="General"):
    cd = CategoryChartData()
    cd.categories = cats
    for name, vals in series:
        cd.add_series(name, vals)
    kind = XL_CHART_TYPE.BAR_CLUSTERED if horizontal else XL_CHART_TYPE.COLUMN_CLUSTERED
    ch = s.shapes.add_chart(kind, Inches(x), Inches(y), Inches(w), Inches(h), cd).chart
    ch.font.size, ch.font.name = Pt(12), BODY
    ch.has_legend = legend
    if legend:
        ch.legend.position, ch.legend.include_in_layout = XL_LEGEND_POSITION.BOTTOM, False
    ch.value_axis.visible = False
    ch.value_axis.has_major_gridlines = False
    ch.category_axis.format.line.fill.background()
    if horizontal:
        ch.category_axis.reverse_order = True
    for ser, col in zip(ch.plots[0].series, colors):
        ser.format.fill.solid()
        ser.format.fill.fore_color.rgb = col
    pl = ch.plots[0]
    pl.gap_width, pl.has_data_labels = 55, True
    pl.data_labels.position, pl.data_labels.font.size = XL_LABEL_POSITION.OUTSIDE_END, Pt(12)
    pl.data_labels.number_format, pl.data_labels.number_format_is_linked = fmt, False
    return ch


def s_outcome(prs, n):
    s = slide(prs, "Outcome: 115 findings on the real package", n, "Results", "FEASIBILITY  ·  30 MARKS",
              "Run run-a38ecacd. Structure-count findings are real differences between documents; an engineer decides if each is an error.")
    for i, (k, v) in enumerate([("Critical", 2), ("Major", 26), ("Minor", 68), ("Advisory", 19)]):
        x = M + i * 1.12
        card(s, x, 1.95, 1.02, 1.15, SEV[k])
        text(s, x, 2.02, 1.02, 0.6, [str(v)], size=26, color=WHITE, bold=True, align=PP_ALIGN.CENTER)
        text(s, x, 2.65, 1.02, 0.3, [k], size=11, color=WHITE, bold=True, align=PP_ALIGN.CENTER)
    cats = ["Arithmetic", "Continuity", "Code compliance", "Completeness", "Data quality", "Chainage", "Cross-document", "Project identity"]
    bar_chart(s, M - 0.1, 3.15, 4.6, 3.0, cats, [("Findings", [42, 19, 15, 10, 9, 8, 8, 4])], [BLUE])
    rows = [["Severity", "What it found"],
            ["Critical", "Slide 1 names NH-154 instead of the project highway NH-753B"],
            ["Major", "Project end chainage 172+898 here, 172+900 in other documents"],
            ["Major", "One 80 km/h curve row lists 360 m minimum radius; 58 of 59 others say 230 m"],
            ["Major", "Estimate shows 8.00 where quantity x rate gives 10.00"],
            ["Major", "7 structure counts differ between the DPR table and the estimate"],
            ["Minor", "38 sheets with #REF! or #N/A cells, up to 44 on one sheet"]]
    table(s, 5.5, 1.95, rows, [1.05, 6.05], size=12, row_h=0.6)
    why(s, "Proof on a real package: findings span 10 of 15 documents and 18 distinct checks, every one with a source quote. Advisory fell from 165 to 19 as matching tightened.")


def s_accuracy(prs, n):
    s = slide(prs, "Accuracy: measured, with the causes of every miss", n, "Reliability", "FEASIBILITY  ·  30 MARKS",
              "Seeded errors: 12 self-authored, so a regression test. Planted-error sets: invented projects; three were tuned after their first run, NH-48B was not.")
    stat(s, M, 1.95, 2.0, "1.00", "precision, 0 false alarms")
    stat(s, M + 2.2, 1.95, 2.0, "8 / 12", "seeded errors found", SAGE)
    stat(s, M + 4.4, 1.95, 2.0, "8 / 8", "on NH-48B, first run, never tuned", BLUE)
    text(s, M, 3.4, 6.4, 0.3, ["Planted errors found, four invented projects"], size=14, bold=True)
    bar_chart(s, M - 0.1, 3.7, 6.6, 2.5, ["NH-927", "NH-611", "NH-731", "NH-48B"], [("Without AI", [75, 56, 60, 50]), ("With AI", [100, 100, 100, 100])],
              [SLATE, BLUE], horizontal=False, legend=True, fmt='0"%"')
    text(s, 7.6, 1.95, 5, 0.3, ["Reading the numbers"], size=14, bold=True)
    pts = ["The AI layer lifts planted-error recall from 62% (24 of 39, re-run 14 Dec) to all 39 on the recorded run; its first-run scores were 10/12, 6/9, 7/10 and 8/8.",
           "The 4 seeded misses are length edits in one schedule PDF where our test injector breaks the table, not a detector fault.",
           "Without AI the misses are prose counts, column-name mapping and rule-versus-data checks, which are exactly what the AI stages add.",
           "Every finding carries a re-verified quote, so a wrong finding is visible in one click."]
    text(s, 7.6, 2.4, 5.0, 3.8, [(t, {"space": 9}) for t in pts], size=12.5)
    why(s, "Reliability is measured, not claimed: zero false alarms in the seeded test, every miss has a named cause, and the unseen-project result is reported first-run.")


def s_scale(prs, n):
    s = slide(prs, "Scalability and sustainability: knowledge that compounds", n, "Scale", "SCALABILITY & SUSTAINABILITY  ·  20 MARKS",
              "Rule reuse is by clause hash. Throughput: about a minute for the 15-document package once ingested; first read of scanned pages is slower.")
    p = crop_bg(IMG / "rules3.jpg")
    w, h = Image.open(p).size
    pic(s, p, M, 1.95, w=7.4, rounded=False)
    ih = 7.4 * h / w
    text(s, M, 1.95 + ih + 0.1, 7.4, 0.5, ["Each officer approval becomes a reusable rule, so the second project starts smarter than the first."], size=12, color=MUTED)
    stats = [("0", "code changes for a new project: point it at a folder", BLUE), ("1 line", "to change a severity: config/severity_policy.json", SAGE), ("100%", "of decisions stored and printed in every report", BLUE)]
    for i, (big, small, col) in enumerate(stats):
        y = 1.95 + i * 1.4
        card(s, 8.4, y, 4.2, 1.25)
        text(s, 8.65, y + 0.12, 1.6, 0.7, [big], size=24, color=col, bold=True)
        text(s, 8.65, y + 0.72, 3.8, 0.5, [small], size=11.5, color=MUTED)
    dims = [("Cost", "Python and SQLite on a laptop; AI on free tiers"), ("Offline", "Core checks need no network or key"),
            ("Extensible", "A check is one function; 20 exist today"), ("Auditable", "Every decision and note is exported")]
    for i, (t, d) in enumerate(dims):
        x = M + i * 3.04
        card(s, x, 4.75, 2.85, 1.25, GREY_T)
        text(s, x + 0.2, 4.85, 2.5, 0.3, [t], size=14, bold=True)
        text(s, x + 0.2, 5.25, 2.5, 0.7, [d], size=11.5, color=MUTED)
    why(s, "Scalability is a folder, not a project: no code per DPR. Sustainability is the officer loop, which makes the rule library grow with every review.")


def s_road(prs, n):
    s = slide(prs, "The roadmap: every boundary has a next step", n, "What we are building next", "SCALABILITY & SUSTAINABILITY  ·  20 MARKS",
              "Boundaries are from docs/technical.md. Framed as the product roadmap.")
    rows = [["Today", "Next", "What it unlocks"],
            ["Drawings read from their text layer", "Vector parsing of drawings and GADs", "Geometry checks against codes"],
            ["Rules approved one by one", "A versioned IRC and MoRTH rule library", "Day-one compliance checks"],
            ["Borderless and scanned tables are noisy", "Table-structure models", "Higher recall on schedules"],
            ["One chainage system at a time", "A chainage-equation solver", "Multi-section alignments"],
            ["Cloud AI free-tier quotas", "On-premise language models", "Large runs, data stays in NHAI"],
            ["Single reviewer view", "Multi-officer audit trail, PMIS link", "Appraisal-committee workflow"],
            ["First read of scans takes tens of minutes", "Parallel, incremental ingestion", "Minutes per revision"]]
    table(s, M, 1.95, rows, [4.0, 4.1, 3.8], size=12.5, row_h=0.52)
    why(s, "Sustainable by design: each limitation today is paired with a concrete next step, and the officer's accept and dismiss decisions are the data that will tune it.")


def s_close(prs, n):
    s = slide(prs, "Submission: complete, documented, runnable", n, "Deliverables and documentation", "PRESENTATION & DOCUMENTATION  ·  20 MARKS",
              "Maps one-to-one to the five deliverables in the public notice.")
    rows = [["Required by NHAI", "Where"], ["1. Concept note", "docs/concept_note.md"], ["2. Working demo", "python -m dpr.api, then cd web && npm run dev; docs/demo_script.md"],
            ["3. Sample outputs with evidence", "docs/sample_outputs/ (XLSX, HTML, PDF)"], ["4. Technical documentation", "docs/technical.md, accuracy_summary.md, generalisation_test.md"],
            ["5. Source code", "github.com/Kanishkp19/nhai, with README and diagrams"]]
    table(s, M, 1.95, rows, [3.0, 5.0], size=12, row_h=0.55)
    cards = [("Innovation", "30", "Rules learned from documents, grounding gate, officer-capped severity"), ("Feasibility", "30", "Real package: 115 findings, 0 false alarms in seeded test"),
             ("Scalability", "20", "Folder in, findings out; approvals become reusable rules"), ("Documentation", "20", "9 documents, 38 tests, demo script, sample outputs")]
    for i, (t, m, d) in enumerate(cards):
        x, y = 9.0 + (i % 2) * 1.9, 1.95 + (i // 2) * 1.85
        card(s, x, y, 1.78, 1.7, BLUE if i % 3 == 0 else WHITE)
        fg = WHITE if i % 3 == 0 else INK
        text(s, x + 0.15, y + 0.1, 1.5, 0.3, [t], size=12, color=fg, bold=True)
        text(s, x + 0.15, y + 0.4, 1.5, 0.5, [m], size=22, color=WHITE if i % 3 == 0 else BLUE, bold=True)
        text(s, x + 0.15, y + 0.95, 1.5, 0.75, [d], size=9.5, color=BLUE_T if i % 3 == 0 else MUTED)
    text(s, M, 5.4, 8, 0.6, [("Kanishk Pandey", {"bold": True, "size": 14}), ("Every finding is a suggestion for the reviewing officer. The NHAI sample is not in the repository.", {"size": 11.5, "color": MUTED})])
    why(s, "Documentation is complete and navigable: five deliverables, nine documents, a six-minute demo script, three sample export formats and a run guide.")


def main() -> None:
    """Assemble and save the deck."""
    prs = Presentation()
    prs.slide_width = Inches(W)
    prs.slide_height = Inches(H)
    s_cover(prs)
    order = [s_problem, s_solution, s_arch, s_data, s_outcome, s_accuracy, s_scale, s_road, s_close]
    for n, fn in enumerate(order, 2):
        fn(prs, n)
    OUT.parent.mkdir(exist_ok=True)
    prs.save(OUT)
    print(OUT, len(order) + 1, "slides")


if __name__ == "__main__":
    main()
