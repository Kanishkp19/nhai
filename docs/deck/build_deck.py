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
    blob(s, 8.4, 0.5, 5.6, SAGE_T)
    blob(s, -1.2, -1.6, 3.4, BLUE_T)
    pic(s, IMG / "hero.jpg", 9.0, 0.75, h=5.2)
    pill(s, M, 0.6, 3.9, 0.36, "NHAI INNOVATION HACKATHON 8.0", BLUE, WHITE, 11)
    text(s, M, 1.15, 8.2, 1.0, ["DPR Review Assistant"], size=46, font=HEAD, bold=True)
    text(s, M, 2.1, 7.9, 1.0, ["We built the second pair of eyes a reviewing officer never has time for. "
                              "It reads all 774 pages, and shows its proof for everything it flags."], size=17, color=MUTED)
    stats = [("774", "pages read across 15 documents in 4 file formats"), ("6,113", "facts extracted, each tied to a page or cell"),
             ("115", "findings on the real NHAI sample, 2 of them critical"), ("402 / 402", "evidence quotes re-found in the source"),
             ("0", "false alarms in the seeded-error test"), ("20", "automated checks, 38 tests passing")]
    for i, (big, small) in enumerate(stats):
        x, y = M + (i % 3) * 2.7, 3.3 + (i // 3) * 1.6
        c = card(s, x, y, 2.52, 1.42, WHITE if i % 2 == 0 else (BLUE_T if i % 4 == 1 else SAGE_T))
        c.rotation = (-1.2, 1.0)[i % 2]
        text(s, x + 0.22, y + 0.14, 2.1, 0.6, [big], size=28, color=BLUE if i % 2 == 0 else SAGE, font=HEAD, bold=True)
        text(s, x + 0.22, y + 0.78, 2.1, 0.6, [small], size=11.5, color=MUTED)
    for i, (t, m) in enumerate([("Innovation", 30), ("Feasibility", 30), ("Scalability", 20), ("Presentation", 20)]):
        pill(s, M + i * 2.1, 6.6, 1.95, 0.38, f"{t} · {m}", WHITE, BLUE, 11)
    s.notes_slide.notes_text_frame.text = ("Open with numbers. All figures are from the stored run on the NHAI sample (run-a38ecacd) and the 14 Dec re-runs. "
                                           "The seeded test found 8 of 12 with no false alarms.")


def s_problem(prs, n):
    s = slide(prs, "774 pages, one afternoon, one officer", n, "The problem", "FEASIBILITY  ·  30 MARKS",
              "Problem and the five asked areas are paraphrased from the public notice. Drawings and GADs are read from their text layer today.")
    pts = [("Review is sampled.", "Hundreds of pages per package, so nobody can check it all."), ("It depends on who reviews.", "What gets caught varies with experience and workload."),
           ("Compliance is by hand.", "IRC, MoRTH and circulars checked against evolving references."), ("Errors show up late.", "Duplicates and bad sums often surface only at execution.")]
    for i, (t, d) in enumerate(pts):
        y = 2.0 + i * 0.95
        badge(s, M, y, 0.6, str(i + 1), BLUE if i % 2 == 0 else SAGE, WHITE, 16)
        text(s, M + 0.8, y - 0.02, 4.0, 0.3, [t], size=15, font=HEAD, bold=True)
        text(s, M + 0.8, y + 0.32, 4.0, 0.55, [d], size=12, color=MUTED)
    text(s, 5.9, 1.85, 6.7, 0.3, ["The five things NHAI asked for, and what we built"], size=14, font=HEAD, bold=True)
    rows = [["Asked for", "What we built", "Status"],
            ["i. Information extraction", "6,113 facts from text, tables, sheets, slides, maps", "Built"],
            ["ii. Technical validation", "Requirements learned from schedules, applied to tables and curves", "Built"],
            ["iii. Schedule validation", "Chainage continuity, lengths, totals, cross-document values", "Built"],
            ["iv. Completeness checks", "Gaps, duplicates, numbering, counts across documents", "Built"],
            ["v. Review observations", "Evidence, severity, action, officer decision, 3 export formats", "Built"]]
    table(s, 5.9, 2.25, rows, [2.1, 3.9, 0.7], size=11, row_h=0.57)
    why(s, "The notice asks for reliability and explainability, not a chatbot. We cover all five areas on text, tables and schedules; drawings are next (slide 9).")


def s_solution(prs, n):
    s = slide(prs, "Five steps, and four reasons to trust the result", n, "The solution", "INNOVATION  ·  30 MARKS",
              "The five steps are the whole product; the four cards are what is new about it.", bg=SAGE_T, tint=WHITE)
    steps = [("Read", "PDF, Excel, slides, maps, scans"), ("Extract", "values with page and cell"), ("Check", "20 checks in plain code"),
             ("Prove", "quote found again in source"), ("Review", "officer accepts or dismisses")]
    card(s, M + 0.4, 2.46, 4 * 2.45, 0.05, SAGE, MSO_SHAPE.RECTANGLE)
    for i, (t, d) in enumerate(steps):
        x = M + i * 2.45
        badge(s, x, 2.05, 0.85, str(i + 1), BLUE if i % 2 == 0 else INK, WHITE, 20)
        text(s, x, 3.0, 2.2, 0.3, [t], size=16, font=HEAD, bold=True)
        text(s, x, 3.36, 2.2, 0.5, [d], size=11.5, color=MUTED)
    cards = [("Rules from your own documents", "Two independent readings must agree, then an officer approves.", "233 read, 25 agreed", BLUE),
             ("A grounding gate", "Every quote is searched for again in the source, or the finding is dropped.", "402 of 402 verified", SAGE),
             ("Maths is plain code", "The AI proposes what to compare. Python does the comparing.", "79% of facts, no AI", BLUE),
             ("Officer in the loop", "An unapproved rule can never push a finding above Advisory.", "14 of 14 capped", SAGE)]
    for i, (t, d, f, col) in enumerate(cards):
        x = M + i * 3.04
        card(s, x, 4.0, 2.85, 1.85)
        text(s, x + 0.22, 4.12, 2.4, 0.35, [f], size=15, color=col, font=HEAD, bold=True)
        text(s, x + 0.22, 4.55, 2.45, 0.5, [t], size=13, bold=True)
        text(s, x + 0.22, 5.08, 2.45, 0.75, [d], size=11, color=MUTED)
    why(s, "The notice asked for explainability over a general chatbot. Each of these four removes one way an automated finding could mislead an officer.")


def s_arch(prs, n):
    s = slide(prs, "Nothing exotic under the hood", n, "Architecture", "FEASIBILITY  ·  30 MARKS",
              "Validators are pure functions: check(store) returns issues. The pipeline isolates each so one failure never stops a run.", bg=BLUE_T, tint=WHITE)
    cols = [("Ingest", "PyMuPDF, pdfplumber, openpyxl, python-pptx, KMZ. OCR and Docling for scans"), ("Store", "SQLite with FTS5. 8 tables: pages, tables, facts, rules, findings, evidence"),
            ("Extract", "Callouts, tables, identity lines. Optional AI: LangExtract, DSPy"), ("Check", "20 checks as pure functions. Learned rules applied row by row"),
            ("Prove and rank", "Quote re-found in source. Severity from a policy file"), ("Review", "Python API, Next.js 16 UI, XLSX, HTML and PDF reports")]
    card(s, M + 0.3, 2.47, W - 2 * M - 0.6, 0.07, SAGE, MSO_SHAPE.RECTANGLE)
    for i, (t, d) in enumerate(cols):
        x = M + i * 2.0
        badge(s, x + 0.55, 2.05, 0.85, str(i + 1), BLUE if i % 2 == 0 else SAGE, WHITE, 20)
        text(s, x, 3.05, 1.9, 0.35, [t], size=15, font=HEAD, bold=True, align=PP_ALIGN.CENTER)
        text(s, x + 0.05, 3.45, 1.8, 1.3, [d], size=11, color=MUTED, align=PP_ALIGN.CENTER)
    card(s, M, 4.75, 5.9, 1.1, WHITE)
    text(s, M + 0.25, 4.83, 5.4, 0.3, ["AI layer: optional, behind a cache"], size=13, font=HEAD, bold=True)
    text(s, M + 0.25, 5.15, 5.4, 0.7, ["Gemini or Groq, or a local Ollama model, with rate limiter and JSON guard. With no key at all, the deterministic path runs end to end."], size=11)
    card(s, 6.8, 4.75, 5.83, 1.1, WHITE)
    text(s, 7.05, 4.83, 5.4, 0.3, ["Engineering facts"], size=13, font=HEAD, bold=True)
    text(s, 7.05, 5.15, 5.4, 0.7, ["About 5,700 lines of Python, 20 validators, 31 unit and 7 integration tests. One settings file, one severity policy file. Runs on a laptop."], size=11)
    why(s, "Standard, free components on one machine, each stage testable alone. That is what makes it usable in an NHAI office, not just demonstrable.")


def s_data(prs, n):
    s = slide(prs, "Every fact keeps its home address", n, "Data handled", "FEASIBILITY  ·  30 MARKS",
              "Counts from out/dpr.sqlite. Pages by source: 650 native text, 85 spreadsheet sheets, 39 slides.")
    steps = [("774", "pages"), ("501", "tables"), ("6,113", "facts"), ("233", "rules read"), ("115", "findings")]
    fills = [GREY_T, BLUE_T, BLUE_T, SAGE_T, BLUE]
    hs = [1.9, 1.7, 1.5, 1.3, 1.15]
    for i, (big, lab) in enumerate(steps):
        x, h = M + i * 2.42, hs[i]
        y = 2.85 - h / 2
        card(s, x, y, 2.3, h, fills[i], radius=0.12)
        last = i == 4
        text(s, x, y, 2.3, h * 0.62, [big], size=28, font=HEAD, bold=True, color=WHITE if last else BLUE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.BOTTOM)
        text(s, x, y + h * 0.66, 2.3, 0.35, [lab], size=13, color=WHITE if last else MUTED, align=PP_ALIGN.CENTER)
    text(s, M, 4.0, 8, 0.3, ["Where the 6,113 facts come from"], size=14, font=HEAD, bold=True)
    parts = [("Key-value callouts", 2134, BLUE), ("Table cells", 1983, INK), ("AI reading", 1310, SAGE), ("Identity lines", 686, SLATE)]
    x, total, bw = M, 6113, W - 2 * M
    for name, v, col in parts:
        w = bw * v / total
        card(s, x, 4.38, w - 0.05, 0.5, col, radius=0.3)
        text(s, x + 0.15, 4.38, w - 0.3, 0.5, [f"{v / total:.0%}"], size=13, color=WHITE, bold=True, anchor=MSO_ANCHOR.MIDDLE)
        text(s, x + 0.05, 4.93, w - 0.1, 0.3, [f"{name} ({v:,})"], size=11, color=MUTED)
        x += w
    text(s, M, 5.3, W - 2 * M, 0.5, ["PDF (11 files): native text, tables rebuilt cell by cell, OCR for scans. Excel (2): values and formulas recomputed. PowerPoint and KMZ (2): slide text and placemarks. "
                                       "Each fact keeps document, page, sheet and cell."], size=11.5, color=MUTED)
    why(s, "It handles the formats NHAI actually sends and never loses where a number came from, which is what makes every observation checkable.")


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
    s = slide(prs, "What it found on the real package", n, "Results", "FEASIBILITY  ·  30 MARKS",
              "Run run-a38ecacd. Structure-count findings are real differences between documents; an engineer decides if each is an error.", bg=SAGE_T, tint=WHITE)
    text(s, M, 1.7, 3.6, 1.2, ["115"], size=72, color=BLUE, font=HEAD, bold=True)
    text(s, M, 2.95, 3.6, 0.5, ["findings, across 10 of 15 documents and 18 different checks"], size=12.5, color=MUTED)
    for i, (k, v) in enumerate([("Critical", 2), ("Major", 26), ("Minor", 68), ("Advisory", 19)]):
        x, y = M + (i % 2) * 1.85, 3.75 + (i // 2) * 1.0
        badge(s, x, y, 0.8, str(v), SEV[k], WHITE, 17)
        text(s, x + 0.9, y, 0.9, 0.8, [k], size=12, bold=True, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 4.5, 1.8, 3.9, 0.3, ["Findings by family"], size=14, font=HEAD, bold=True)
    cats = ["Arithmetic", "Continuity", "Code compliance", "Completeness", "Data quality", "Chainage", "Cross-document", "Project identity"]
    bar_chart(s, 4.4, 2.1, 4.1, 3.7, cats, [("Findings", [42, 19, 15, 10, 9, 8, 8, 4])], [BLUE])
    text(s, 8.8, 1.8, 3.9, 0.3, ["A reviewer might have missed"], size=14, font=HEAD, bold=True)
    items = [("Critical", "Slide 1 names NH-154, not the project highway NH-753B."), ("Major", "Project end chainage 172+898 here, 172+900 elsewhere."),
             ("Major", "One 80 km/h curve lists 360 m minimum radius; 58 of 59 others say 230 m."), ("Major", "Estimate shows 8.00 where quantity x rate gives 10.00."),
             ("Major", "7 structure counts differ between DPR table and estimate."), ("Minor", "38 sheets with #REF! or #N/A cells.")]
    for i, (k, t) in enumerate(items):
        y = 2.2 + i * 0.6
        blob(s, 8.8, y + 0.07, 0.16, SEV[k])
        text(s, 9.1, y, 3.5, 0.6, [t], size=11)
    why(s, "Proof on a real package, not a demo: every finding carries a source quote, and Advisory fell from 165 to 19 as matching tightened.")


def s_accuracy(prs, n):
    s = slide(prs, "How often is it right? The straight answer", n, "Reliability", "FEASIBILITY  ·  30 MARKS",
              "Seeded errors: 12 self-authored, so a regression test. Planted-error sets: invented projects; three were tuned after their first run, NH-48B was not.")
    for i, (big, small, col) in enumerate([("1.00", "precision, 0 false alarms", BLUE), ("8 / 12", "seeded errors found", SAGE), ("8 / 8", "NH-48B, first run, never tuned", BLUE)]):
        x = M + i * 2.15
        c = card(s, x, 1.95, 2.0, 1.25, WHITE)
        c.rotation = (-1.0, 0.8, -0.6)[i]
        text(s, x + 0.2, 2.03, 1.7, 0.6, [big], size=26, color=col, font=HEAD, bold=True)
        text(s, x + 0.2, 2.7, 1.7, 0.5, [small], size=11, color=MUTED)
    text(s, M, 3.45, 6.4, 0.3, ["Planted errors found, four invented projects"], size=14, font=HEAD, bold=True)
    bar_chart(s, M - 0.1, 3.7, 6.5, 2.2, ["NH-927", "NH-611", "NH-731", "NH-48B"], [("Without AI", [75, 56, 60, 50]), ("With AI", [100, 100, 100, 100])],
              [SLATE, BLUE], horizontal=False, legend=True, fmt='0"%"')
    text(s, 7.6, 1.95, 5, 0.3, ["Reading the numbers"], size=14, font=HEAD, bold=True)
    pts = ["The AI layer lifts planted-error recall from 62% (24 of 39, re-run 14 Dec) to all 39 on the recorded run; its first-run scores were 10/12, 6/9, 7/10 and 8/8.",
           "The 4 seeded misses are length edits in one schedule PDF where our test injector breaks the table, not a detector fault.",
           "Without AI the misses are prose counts, column-name mapping and rule-versus-data checks, exactly what the AI stages add.",
           "Every finding carries a re-verified quote, so a wrong finding is visible in one click."]
    text(s, 7.6, 2.4, 5.0, 3.5, [(t, {"space": 9}) for t in pts], size=12.5)
    why(s, "Reliability is measured, not claimed: zero false alarms in the seeded test, a named cause for every miss, and the unseen-project result reported first-run.")


def s_scale(prs, n):
    s = slide(prs, "It gets smarter every time an officer says yes", n, "Scale", "SCALABILITY & SUSTAINABILITY  ·  20 MARKS",
              "Rule reuse is by clause hash. Throughput: about a minute for the 15-document package once ingested; first read of scanned pages is slower.", bg=BLUE_T, tint=WHITE)
    p = crop_bg(IMG / "rules3.jpg")
    w, h = Image.open(p).size
    pic(s, p, M, 1.95, w=7.4)
    ih = 7.4 * h / w
    text(s, M, 1.95 + ih + 0.1, 7.4, 0.5, ["Each approval becomes a reusable rule, so the second project starts smarter than the first."], size=12, color=MUTED, font=HEAD)
    stats = [("0", "code changes for a new project: point it at a folder", BLUE), ("1 line", "to change a severity: config/severity_policy.json", SAGE), ("100%", "of decisions stored and printed in every report", BLUE)]
    for i, (big, small, col) in enumerate(stats):
        y = 1.95 + i * 1.28
        card(s, 8.4, y, 4.2, 1.15)
        text(s, 8.65, y + 0.1, 1.7, 0.6, [big], size=24, color=col, font=HEAD, bold=True)
        text(s, 8.65, y + 0.64, 3.8, 0.5, [small], size=11, color=MUTED)
    dims = [("Cost", "Python and SQLite on a laptop; AI on free tiers"), ("Offline", "Core checks need no network or key"),
            ("Extensible", "A check is one function; 20 exist today"), ("Auditable", "Every decision and note is exported")]
    for i, (t, d) in enumerate(dims):
        x = M + i * 3.04
        card(s, x, 4.85, 2.85, 0.95, WHITE)
        text(s, x + 0.2, 4.92, 2.5, 0.3, [t], size=13, font=HEAD, bold=True)
        text(s, x + 0.2, 5.25, 2.5, 0.5, [d], size=11, color=MUTED)
    why(s, "Scalability is a folder, not a project: no code per DPR. Sustainability is the officer loop, so the rule library grows with every review.")


def s_road(prs, n):
    s = slide(prs, "Where we go from here", n, "The roadmap", "SCALABILITY & SUSTAINABILITY  ·  20 MARKS",
              "Boundaries are from docs/technical.md. Framed as the product roadmap.", bg=SAGE_T, tint=WHITE)
    rows = [("Drawings read from their text layer", "Vector parsing of drawings and GADs", "Geometry checks against codes"),
            ("Rules approved one by one", "A versioned IRC and MoRTH rule library", "Day-one compliance checks"),
            ("Scanned and borderless tables are noisy", "Table-structure models", "Higher recall on schedules"),
            ("One chainage system at a time", "A chainage-equation solver", "Multi-section alignments"),
            ("Cloud AI free-tier quotas", "On-premise language models", "Large runs, data stays in NHAI"),
            ("Single reviewer view", "Multi-officer audit trail and PMIS link", "Appraisal-committee workflow"),
            ("First read of scans takes tens of minutes", "Parallel, incremental ingestion", "Minutes per revision")]
    for x, t in ((M, "TODAY"), (5.55, "NEXT"), (10.0, "WHAT IT UNLOCKS")):
        text(s, x + 0.15, 1.7, 2.6, 0.25, [t], size=10.5, color=BLUE, bold=True)
    for i, (a, b, c) in enumerate(rows):
        y = 2.0 + i * 0.55
        card(s, M, y, 4.5, 0.46, WHITE, radius=0.5)
        text(s, M + 0.2, y, 4.1, 0.46, [a], size=11.5, anchor=MSO_ANCHOR.MIDDLE)
        text(s, 5.2, y, 0.3, 0.46, [">"], size=16, color=BLUE, bold=True, anchor=MSO_ANCHOR.MIDDLE)
        card(s, 5.55, y, 4.3, 0.46, BLUE, radius=0.5)
        text(s, 5.75, y, 3.9, 0.46, [b], size=11.5, color=WHITE, bold=True, anchor=MSO_ANCHOR.MIDDLE)
        text(s, 10.15, y, 2.6, 0.46, [c], size=11, color=MUTED, anchor=MSO_ANCHOR.MIDDLE)
    why(s, "Each limit today is paired with a concrete next step, and the officer's accept and dismiss decisions are the data that will tune it.")


def s_close(prs, n):
    s = slide(prs, "Everything you asked for, in one folder", n, "Deliverables", "PRESENTATION & DOCUMENTATION  ·  20 MARKS",
              "Maps one-to-one to the five deliverables in the public notice.", bg=BLUE_T, tint=WHITE)
    rows = [["Required by NHAI", "Where"], ["1. Concept note", "docs/concept_note.md"], ["2. Working demo", "python -m dpr.api, then cd web && npm run dev; docs/demo_script.md"],
            ["3. Sample outputs with evidence", "docs/sample_outputs/ (XLSX, HTML, PDF)"], ["4. Technical documentation", "docs/technical.md, accuracy_summary.md, generalisation_test.md"],
            ["5. Source code", "github.com/Kanishkp19/nhai, with README and diagrams"]]
    table(s, M, 1.95, rows, [2.9, 4.9], size=12, row_h=0.55)
    cards = [("Innovation", "30", "Rules learned from documents, grounding gate, capped severity"), ("Feasibility", "30", "Real package: 115 findings, 0 false alarms in seeded test"),
             ("Scalability", "20", "Folder in, findings out; approvals become reusable rules"), ("Documentation", "20", "9 documents, 38 tests, demo script, sample outputs")]
    for i, (t, m, d) in enumerate(cards):
        x, y = 8.8 + (i % 2) * 2.0, 1.95 + (i // 2) * 1.85
        c = card(s, x, y, 1.88, 1.7, BLUE if i in (0, 3) else WHITE)
        c.rotation = (-1.0, 0.8, 0.8, -1.0)[i]
        fg = WHITE if i in (0, 3) else INK
        text(s, x + 0.15, y + 0.1, 1.6, 0.3, [t], size=12, color=fg, bold=True)
        text(s, x + 0.15, y + 0.4, 1.6, 0.5, [m], size=22, color=WHITE if i in (0, 3) else BLUE, font=HEAD, bold=True)
        text(s, x + 0.15, y + 0.95, 1.6, 0.75, [d], size=9.5, color=BLUE_T if i in (0, 3) else MUTED)
    text(s, M, 5.3, 7.8, 0.6, [("Thank you.  Kanishk Pandey", {"bold": True, "size": 16, "font": HEAD}), ("Every finding is a suggestion for the reviewing officer. The NHAI sample is not in the repository.", {"size": 11.5, "color": MUTED})])
    why(s, "Five deliverables, nine documents, a six-minute demo script, three sample export formats and a run guide: complete and easy to navigate.")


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
