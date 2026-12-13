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
    pic(s, IMG / "cover.jpg", 0, 0, w=W, rounded=False)
    card(s, 0.7, 1.2, 6.3, 4.9, DEEP, radius=0.05)
    text(s, 1.2, 1.7, 5.4, 0.3, ["NHAI INNOVATION HACKATHON 8.0"], size=12, color=AMBER, bold=True)
    text(s, 1.2, 2.15, 5.4, 1.8, ["DPR Review Assistant"], size=44, color=WHITE, font=HEAD, bold=True)
    text(s, 1.2, 3.85, 5.3, 1.2, ["A second pair of eyes that reads every page, shows its evidence, and leaves the decision to you."], size=17, color=MIST)
    text(s, 1.2, 5.25, 5.4, 0.6, [("Kanishk Pandey", {"bold": True, "color": WHITE, "size": 14}), ("github.com/Kanishkp19/nhai", {"color": AMBER, "size": 12})])
    s.notes_slide.notes_text_frame.text = "Open with the promise: every observation links to its source, and the officer decides."


def s_problem(prs, n):
    s = slide(prs, "Nobody can read 774 pages twice", n, "The problem", "Problem paraphrased from the public notice. Counts are from the sample package as ingested.")
    pic(s, IMG / "problem.jpg", M, 2.0, h=4.6)
    x = 6.2
    text(s, x, 2.0, 6.4, 1.6, ["A DPR runs to hundreds of pages across reports, schedules, estimates and maps. "
                                "So review ends up sample-based, and what gets caught depends on who has the time."], size=17)
    stat(s, x, 3.55, 1.95, "774", "pages in the sample")
    stat(s, x + 2.2, 3.55, 1.95, "15", "documents", AMBER)
    stat(s, x + 4.4, 3.55, 1.95, "4", "file formats", SLATE)
    text(s, x, 5.1, 6.4, 1.5, ["Errors that slip through, such as a wrong chainage, a miscounted bridge or a bad total, tend to surface only at the execution stage."], size=15, color=MUTED)


def s_flow(prs, n):
    s = slide(prs, "How it works, in five steps", n, "Architecture",
              "The AI suggests what to compare, plain Python does the comparing. A finding whose quote cannot be re-found never reaches the officer.")
    p = crop_bg(IMG / "pipeline2.jpg")
    w, h = Image.open(p).size
    pic(s, p, (W - 4.1 * w / h) / 2, 1.95, h=4.1, rounded=False)
    text(s, M, 6.25, W - 2 * M, 0.7, ["The AI suggests what to compare. Plain code does the comparing. The officer decides."], size=16, color=DEEP, font=HEAD, align=PP_ALIGN.CENTER)


def s_funnel(prs, n):
    s = slide(prs, "From 774 pages to 115 things worth a look", n, "What the numbers show",
              "Counts from the stored run (run-a38ecacd). Facts by extractor: kv 2,134, table 1,983, llm 1,310, identity 686 of 6,113.")
    steps = [("774", "pages read", "650 text, 85 sheets, 39 slides"), ("501", "tables found", "rebuilt cell by cell"),
             ("6,113", "facts pulled out", "a value, its unit, its page"), ("233", "requirements", "read from the schedules"), ("115", "findings", "each with a source quote")]
    cw = 2.2
    for i, (big, lab, sub) in enumerate(steps):
        x = M + i * (cw + 0.22)
        col = DEEP if i == 4 else WHITE
        card(s, x, 2.0, cw, 1.9, col)
        text(s, x + 0.2, 2.15, cw - 0.4, 0.7, [big], size=34, color=AMBER if i == 4 else TEAL, font=HEAD, bold=True)
        text(s, x + 0.2, 2.9, cw - 0.4, 0.4, [lab], size=15, color=WHITE if i == 4 else DEEP, bold=True)
        text(s, x + 0.2, 3.3, cw - 0.4, 0.5, [sub], size=11, color=MIST if i == 4 else MUTED)
    text(s, M, 4.3, 8, 0.4, ["Where the 6,113 facts come from"], size=16, color=DEEP, font=HEAD, bold=True)
    parts = [("Key-value callouts", 2134, TEAL), ("Table cells", 1983, DEEP), ("AI reading", 1310, AMBER), ("Identity lines", 686, SLATE)]
    x, total, bw = M, 6113, W - 2 * M
    for name, v, col in parts:
        w = bw * v / total
        card(s, x, 4.8, w - 0.04, 0.55, col, MSO_SHAPE.RECTANGLE)
        text(s, x + 0.1, 4.8, w - 0.2, 0.55, [f"{v / total:.0%}"], size=14, color=WHITE if col != AMBER else INK, bold=True, anchor=MSO_ANCHOR.MIDDLE)
        text(s, x, 5.45, w - 0.1, 0.5, [name], size=12, color=MUTED)
        x += w
    plain(s, 6.15, "Four out of five facts come from plain parsing, not AI. That is why the core checks run offline and can be audited.")


def s_checks(prs, n):
    s = slide(prs, "Seven kinds of mistakes it goes looking for", n, "What it checks", "Twenty validators in total; each family is a module under dpr/validate.")
    cards = [("Schedule gaps", "Row ends at 30+160, the next starts at 30+360.", "CONT-*", AMBER), ("Chainage", "Project ends at 76+200 here, 76+500 there.", "CH-*", TEAL),
             ("Wrong project", "Another highway's name on a slide.", "ID-*", TERRA), ("Arithmetic", "Quantity x rate does not equal the amount.", "ARITH-*", AMBER),
             ("Across documents", "Report says 12 bridges, schedule lists 11.", "XDOC-*", TEAL), ("Code requirements", "Shoulder 1.5 m, schedule says at least 2.5 m.", "REQ-*", AMBER),
             ("Odd values", "A number 40 times its column's usual size.", "OUT-*, DUP-*", TEAL)]
    cw, ch = 2.85, 2.1
    for i, (t, ex, ids, col) in enumerate(cards):
        x, y = M + (i % 4) * (cw + 0.2), 2.1 + (i // 4) * (ch + 0.25)
        card(s, x, y, cw, ch)
        card(s, x + 0.25, y + 0.25, 0.5, 0.09, col, MSO_SHAPE.RECTANGLE)
        text(s, x + 0.25, y + 0.45, cw - 0.5, 0.4, [t], size=17, color=DEEP, font=HEAD, bold=True)
        text(s, x + 0.25, y + 0.95, cw - 0.5, 0.8, [ex], size=13)
        text(s, x + 0.25, y + 1.7, cw - 0.5, 0.3, [ids], size=10, color=MUTED, bold=True)
    x, y = M + 3 * (cw + 0.2), 2.1 + ch + 0.25
    card(s, x, y, cw, ch, DEEP)
    text(s, x + 0.25, y + 0.3, cw - 0.5, 1.5, ["One more rule: if a quote cannot be found again in the source, the finding is dropped."], size=15, color=WHITE, font=HEAD)


def s_stack(prs, n):
    s = slide(prs, "Under the hood", n, "Technology", "All of it runs on a laptop. Every AI component is optional.")
    rows = [["Layer", "What we use", "Why"],
            ["Reading documents", "PyMuPDF, pdfplumber, openpyxl, python-pptx, KMZ parser", "Native text first; tables rebuilt cell by cell"],
            ["Scans", "Tesseract OCR, Docling table model", "Only on pages with no text layer; findings from OCR stay Advisory"],
            ["Store", "SQLite with FTS5 full-text search", "One file; every fact keeps its page and cell"],
            ["Checks", "20 pure Python functions, store in, issues out", "Testable one by one; a failing check never stops a run"],
            ["AI, optional", "Gemini or Groq over REST, local Ollama, LangExtract, DSPy", "Disk cache, rate limiter, JSON guard; works with no key"],
            ["Interface", "Python API (standard library) and Next.js 16 with React 19", "Officer decisions saved back to the same store"],
            ["Reports", "XLSX, HTML and PDF export", "Carry evidence, decisions and notes"]]
    table(s, M, 2.0, rows, [2.1, 5.2, 4.6], size=12.5, row_h=0.5)
    plain(s, 6.2, "Boring, auditable building blocks. The AI is a helper for reading, never the judge.")


def s_example(prs, n):
    s = slide(prs, "How a number becomes a finding", n, "Worked example", "Invented project NH-48B, as in docs/sample_outputs.")
    steps = [("1  Read", "BOQ row: quantity 9,000, rate 1,800, amount 17,200,000.", TEAL), ("2  Recompute", "9,000 x 1,800 = 16,200,000 in plain code.", TEAL),
             ("3  Compare", "Gap of 1,000,000 against a 1 rupee tolerance. Flag.", TEAL), ("4  Prove", "The cells are quoted and re-found on the sheet. If not, drop.", AMBER),
             ("5  Rank", "Policy says ARITH-QxR is Major. Not an unapproved rule, so no cap.", AMBER)]
    cw = 2.25
    for i, (t, d, col) in enumerate(steps):
        x = M + i * (cw + 0.17)
        card(s, x, 2.0, cw, 2.5)
        card(s, x, 2.0, cw, 0.1, col, MSO_SHAPE.RECTANGLE)
        text(s, x + 0.2, 2.3, cw - 0.4, 0.4, [t], size=17, color=DEEP, font=HEAD, bold=True)
        text(s, x + 0.2, 2.9, cw - 0.4, 1.5, [d], size=13)
    card(s, M, 4.8, W - 2 * M, 1.2, DEEP)
    text(s, M + 0.35, 4.95, 5, 0.3, ["WHAT THE OFFICER SEES"], size=11, color=AMBER, bold=True)
    text(s, M + 0.35, 5.3, W - 2 * M - 0.7, 0.6, ["Major  ·  BOQ amount calculation error  ·  Expected 16,200,000 (9,000 x 1,800), observed 17,200,000  ·  Suggested action: correct the amount or the rate and re-total."],
         size=14, color=WHITE)
    plain(s, 6.2, "The AI never does the arithmetic. If the sum is wrong, the code can show exactly which cells it used.")


def s_chainage(prs, n):
    s = slide(prs, "Chainage: the part that looks easy and is not", n, "Validation logic", "Tolerance CH_TOL_M = 1 m in config/settings.py. Normaliser: dpr/normalize/chainage.py.")
    rows = [["Written in the DPR", "Read as", "What the checker does"],
            ["30+160", "km 30 and 160 m, so 30,160 m", "Everything becomes metres on one axis"],
            ["30.160 km", "the same place, written as decimal km", "Same value; the two forms are never confused"],
            ["172+898 and 172+900", "two project ends, 2 m apart", "Beyond the 1 m tolerance, so flagged across documents"],
            ["Design and existing chainage", "two different measuring systems", "Compared only inside a system; flagged when no equation links them"],
            ["Row ends 30+160, next starts 30+360", "a 200 m hole in the schedule", "Interval arithmetic: gap, overlap, and length against To minus From"]]
    table(s, M, 2.0, rows, [3.2, 4.2, 4.5], size=12.5, row_h=0.62)
    plain(s, 6.0, "Roads are measured in chainage, and one project can use several scales. We convert everything to metres, then compare like with like.")


def s_policy(prs, n):
    s = slide(prs, "Severity is a policy file, not a guess", n, "Ranking", "config/severity_policy.json. Changing a rule needs no code change.")
    rows = [["Situation", "Result"],
            ["Every check has a default", "Wrong project name: Critical. Arithmetic, schedule gaps, counts: Major. Error cells, hygiene: Minor."],
            ["Foreign project name on page 1 of a document", "Critical; on any later page, Major"],
            ["Difference over 5% of the value", "Raised to Major"],
            ["Amount over 1 crore rupees", "Raised to Critical"],
            ["Relies on a rule an officer has not approved", "Capped at Advisory, whatever the size"],
            ["A check not listed", "Minor"]]
    table(s, M, 2.0, rows, [4.6, 7.3], size=13, row_h=0.56)
    for i, k in enumerate(SEV):
        x = M + i * 3.05
        card(s, x, 6.05, 2.85, 0.6, SEV[k])
        text(s, x, 6.05, 2.85, 0.6, [k], size=15, color=WHITE if k != "Major" else INK, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)


def s_rules(prs, n):
    s = slide(prs, "Rules come from the project's own schedules", n, "Learned requirements", "Two independent readings of the same pages. Agreement alone does not raise severity; the officer does.")
    p = crop_bg(IMG / "rules2.jpg")
    w, h = Image.open(p).size
    pw = W - 2 * M
    pic(s, p, M, 1.95, w=pw, rounded=False)
    y = 1.95 + pw * h / w + 0.2
    stat(s, M, y, 3.85, "233", "requirements read from the sample")
    stat(s, M + 4.0, y, 3.85, "25", "agreed by both readings", AMBER)
    stat(s, M + 8.0, y, 3.9, "14", "findings held at Advisory until approved", SLATE)


def s_controls(prs, n):
    s = slide(prs, "Why you can trust a finding", n, "Design controls", "Principles from docs/technical.md.", dark=True)
    items = [("Grounded", "Every quote is searched for again in the stored page or cell. No match, no finding."),
             ("Nothing hard-coded", "No road rules in the code. Limits come from your schedules, and you approve them."),
             ("Two readings", "A rule needs two independent passes to agree, and its value must sit in its own clause."),
             ("Capped until approved", "An unapproved rule can never raise a finding above Advisory."),
             ("Fails safe", "One broken check is logged and skipped. The rest of the run carries on."),
             ("Your call", "Every finding says FOR OFFICER REVIEW. Accept or dismiss, with a note on record.")]
    for i, (t, d) in enumerate(items):
        x, y = M + (i % 3) * 4.05, 2.1 + (i // 3) * 2.35
        card(s, x, y, 3.85, 2.1, TEAL if i % 2 == 0 else rgb("14525E"))
        text(s, x + 0.3, y + 0.25, 3.3, 0.4, [t], size=19, color=AMBER, font=HEAD, bold=True)
        text(s, x + 0.3, y + 0.85, 3.3, 1.2, [d], size=13.5, color=WHITE)


def s_finding(prs, n):
    s = slide(prs, "What you see: the claim, the numbers, the source", n, "The review screen", "Screenshot of the Next.js review UI on the sample package.")
    p = OUT.parent / "deck_shots" / "_findings.png"
    Image.open(SHOTS / "findings.jpg").crop((135, 0, 800, 500)).save(p)
    card(s, M - 0.08, 1.97, 6.7, 5.0, WHITE)
    pic(s, p, M, 2.05, h=4.84)
    for i, (t, d) in enumerate([("Numbers side by side", "Expected, observed and the difference, so you see the gap at a glance."),
                                ("A quote you can trust", "Re-found in the stored page or cell before it is shown."),
                                ("Your decision, on record", "Accept or dismiss with a note. It flows into the exports.")]):
        y = 2.1 + i * 1.5
        card(s, 7.75, y, 0.5, 0.5, TEAL, MSO_SHAPE.OVAL)
        text(s, 7.75, y + 0.08, 0.5, 0.3, [str(i + 1)], size=16, color=WHITE, bold=True, align=PP_ALIGN.CENTER)
        text(s, 8.5, y - 0.02, 4.2, 0.4, [t], size=17, color=DEEP, font=HEAD, bold=True)
        text(s, 8.5, y + 0.4, 4.2, 0.9, [d], size=14, color=MUTED)


def bar_chart(s, x, y, w, h, cats, series, colors, horizontal=True, legend=False, fmt='General'):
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


def s_results(prs, n):
    s = slide(prs, "On the NHAI sample: 115 findings, 2 critical", n, "Results", "Counts by severity and by family for run-a38ecacd.")
    for i, (k, v) in enumerate([("Critical", 2), ("Major", 26), ("Minor", 68), ("Advisory", 19)]):
        y = 2.0 + i * 1.1
        card(s, M, y, 3.2, 0.95, SEV[k])
        fg = INK if k == "Major" else WHITE
        text(s, M + 0.25, y, 1.2, 0.95, [str(v)], size=34, color=fg, font=HEAD, bold=True, anchor=MSO_ANCHOR.MIDDLE)
        text(s, M + 1.5, y, 1.6, 0.95, [k], size=16, color=fg, bold=True, anchor=MSO_ANCHOR.MIDDLE)
    cats = ["Arithmetic", "Continuity", "Code compliance", "Completeness", "Data quality", "Chainage", "Cross-document", "Project identity"]
    text(s, 4.4, 2.0, 7, 0.4, ["Findings by family"], size=16, color=DEEP, font=HEAD, bold=True)
    bar_chart(s, 4.3, 2.4, 8.3, 3.7, cats, [("Findings", [42, 19, 15, 10, 9, 8, 8, 4])], [TEAL])
    plain(s, 6.2, "Most findings are arithmetic: the cheapest thing for a person to miss and for code to catch. Advisory fell from 165 to 19 once rules had to match the right element.")


def s_notable(prs, n):
    s = slide(prs, "A few findings, in the officer's words", n, "Results", "Checked against stored evidence on 14 Dec 2026. Structure counts are real differences between documents; an engineer decides if each is an error.")
    rows = [["Family", "Severity", "What it found"],
            ["Wrong project", "Critical", "Presentation slide 1 names NH-154, not the project highway NH-753B"],
            ["Chainage", "Major", "Project end 172+898 here, 172+900 in other documents"],
            ["Curve data", "Major", "One 80 km/h row lists 360 m minimum radius; 58 of 59 others say 230 m"],
            ["Arithmetic", "Major", "Estimate shows 8.00 where quantity x rate gives 10.00"],
            ["Error cells", "Minor", "38 sheets with #REF! or #N/A cells, up to 44 cells on one sheet"],
            ["Structure counts", "Major", "7 counts differ between the DPR table and the estimate; for engineer judgement"]]
    table(s, M, 2.0, rows, [2.1, 1.3, 8.5], size=13, row_h=0.56)
    plain(s, 6.15, "The curve-data finding is the useful kind: a reviewer scanning 59 rows would likely never notice the one that disagrees.")


def s_accuracy(prs, n):
    s = slide(prs, "How accurate is it? Here is the honest answer", n, "Evidence", "On a project it had not seen, it found roughly two thirds to three quarters of the planted errors before fixes.")
    text(s, M, 2.0, 5.2, 0.4, ["12 errors planted in the real package"], size=16, color=DEEP, font=HEAD, bold=True)
    table(s, M, 2.5, [["Measure", "Result"], ["Found", "8 of 12"], ["False alarms", "0"], ["Precision", "1.00"], ["Recall", "0.67"]], [2.7, 1.8], size=13, row_h=0.46)
    text(s, M, 4.95, 4.7, 1.8, ["The four misses are length edits in one schedule PDF, where our test injector breaks the table. Twelve seeds make this a regression check, not a benchmark."],
         size=13, color=MUTED)
    text(s, 6.2, 2.0, 6.4, 0.4, ["Four invented projects: share of planted errors found"], size=16, color=DEEP, font=HEAD, bold=True)
    bar_chart(s, 6.1, 2.4, 6.6, 3.2, ["NH-927", "NH-611", "NH-731", "NH-48B"], [("Without AI", [75, 56, 60, 50]), ("With AI", [100, 100, 100, 100])],
              [SLATE, TEAL], horizontal=False, legend=True, fmt='0"%"')
    text(s, 6.2, 5.7, 6.4, 1.2, ["Without AI: 24 of 39 (62%), re-run 14 Dec. With AI: recorded earlier with Gemini and not repeatable that day (free quota spent); "
                                  "the first-run AI scores were 10/12, 6/9, 7/10 and 8/8, and three projects were tuned after their misses."], size=11.5, color=MUTED)


def s_scale(prs, n):
    s = slide(prs, "Built to be adopted, not just demonstrated", n, "Scalability and sustainability", "Sustainability is the officer loop: approvals persist and carry to the next project.")
    items = [("A new DPR", "Point it at a folder. Approved rules are reused automatically.", TEAL), ("Cost", "Python, SQLite and a web UI on one laptop. AI runs on free tiers behind a cache.", AMBER),
             ("No internet", "The core checks run offline. An optional local model can stand in for the cloud.", TEAL), ("Always current", "Rules come from the project's own schedules and an officer's approval, not code changes.", AMBER),
             ("Easy to extend", "A new check is one function plus one line in a severity policy file.", TEAL), ("Accountable", "Every decision and note is stored and printed in the XLSX, HTML and PDF reports.", AMBER)]
    for i, (t, d, col) in enumerate(items):
        x, y = M + (i % 3) * 4.05, 2.1 + (i // 3) * 2.3
        card(s, x, y, 3.85, 2.05)
        card(s, x, y, 0.12, 2.05, col, MSO_SHAPE.RECTANGLE)
        text(s, x + 0.4, y + 0.25, 3.2, 0.4, [t], size=18, color=DEEP, font=HEAD, bold=True)
        text(s, x + 0.4, y + 0.8, 3.2, 1.2, [d], size=13.5, color=MUTED)
    text(s, M, 6.7, W - 2 * M, 0.3, ["Tested: 31 unit tests and 7 integration tests on the real package pass. About 5,700 lines of Python."], size=12, color=MUTED)


def s_road(prs, n):
    s = slide(prs, "Where it stands today, and the road ahead", n, "Limitations and roadmap", "From docs/technical.md.")
    pic(s, IMG / "road.jpg", M, 2.0, w=5.6)
    card(s, 6.6, 2.0, 2.9, 4.75)
    text(s, 6.85, 2.2, 2.4, 0.4, ["Today"], size=18, color=TERRA, font=HEAD, bold=True)
    text(s, 6.85, 2.75, 2.45, 4.0, ["Reads text, not drawing geometry", "OCR text can be noisy", "Rule checks need an officer's approval",
                                    "About 65 to 70% on a brand-new project before tuning", "First read of scanned pages takes tens of minutes", "Free AI quotas limit big runs"], size=12.5)
    card(s, 9.7, 2.0, 2.95, 4.75, DEEP)
    text(s, 9.95, 2.2, 2.5, 0.4, ["Next"], size=18, color=AMBER, font=HEAD, bold=True)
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
    card(s, M, 5.65, W - 2 * M, 1.0, DEEP)
    text(s, M + 0.35, 5.8, W - 2 * M - 0.7, 0.8, ["Every finding is a suggestion for the reviewing officer. The NHAI sample is not in the repository, and outputs built from it are for NHAI only."],
         size=14, color=WHITE, anchor=MSO_ANCHOR.MIDDLE)


def main() -> None:
    """Assemble and save the deck."""
    prs = Presentation()
    prs.slide_width = Inches(W)
    prs.slide_height = Inches(H)
    s_cover(prs)
    order = [s_problem, s_flow, s_funnel, s_checks, s_stack, s_example, s_chainage, s_policy, s_rules, s_controls, s_finding, s_results, s_notable, s_accuracy, s_scale, s_road, s_box]
    for n, fn in enumerate(order, 2):
        fn(prs, n)
    OUT.parent.mkdir(exist_ok=True)
    prs.save(OUT)
    print(OUT, len(order) + 1, "slides")


if __name__ == "__main__":
    main()
