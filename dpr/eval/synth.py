"""Synthetic second project (NH-927) with planted errors: tests that the tool generalises beyond the sample data.

Run: python -m dpr.eval.synth  -> writes data_synth/ and data_synth/ground_truth.json
Nothing here is derived from the confidential sample DPR; names, numbers and layout are invented.
"""
from __future__ import annotations

import json
from pathlib import Path

import openpyxl
import pymupdf
from pptx import Presentation

OUT = Path("data_synth")
TITLE = ("Upgradation of 2-Lane to 4-Lane of Rampur-Kheda Section (Design Ch. 12+000 to Design Ch. 36+000) "
         "of NH-927 on Hybrid Annuity Mode in the State of Rajasthan")
CSS = "table{border-collapse:collapse}td,th{border:1px solid #444;padding:3px;font-size:9px}p{font-size:10px}h3{font-size:12px}"


def _pdf(path: Path, pages: list[tuple[str, tuple[list[str], list[list]] | None]]) -> None:
    """Each page: (html text, optional (header, rows) drawn as a bordered grid so table detection sees ruling lines)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open()
    for html, table in pages:
        pg = doc.new_page()
        pg.insert_htmlbox(pymupdf.Rect(36, 36, 559, 300), f"<p><i>National Highways Authority of India</i><br>{TITLE}</p>{html}", css=CSS)
        if table:
            _grid(pg, *table)
    doc.subset_fonts()
    doc.save(path, garbage=4, deflate=True)


def _grid(pg: pymupdf.Page, head: list[str], rows: list[list], y0: float = 310.0, row_h: float = 18.0) -> None:
    n = len(head)
    widths = [60 if i == 0 else (523 - 60) / (n - 1) for i in range(n)]
    for r, cells in enumerate([head] + rows):
        x = 36.0
        for c, val in enumerate(cells):
            rect = pymupdf.Rect(x, y0 + r * row_h, x + widths[c], y0 + (r + 1) * row_h)
            pg.draw_rect(rect, color=(0, 0, 0), width=0.6)
            pg.insert_text((rect.x0 + 3, rect.y1 - 5), str(val), fontsize=8)
            x += widths[c]


def _tcs_rows() -> list[list]:
    """Contiguous schedule 12+000 -> 36+000, 30 rows; planted: gap at 20+000, wrong length at row 7."""
    cuts = [12000 + i * 800 for i in range(31)]
    cuts[-1] = 36000
    kinds = ["TCS-1", "TCS-2", "TCS-5", "TCS-1", "TCS-7A", "TCS-11B"]
    rows = []
    for i in range(30):
        a, b = cuts[i], cuts[i + 1]
        length = b - a
        if i == 7:
            length += 100          # E1 stated length differs from To-From
        if i == 10:
            a += 100               # E2 gap: this row starts 100 m after the previous ended
        rows.append([i + 1, f"{a // 1000}+{a % 1000:03d}", f"{b // 1000}+{b % 1000:03d}", length, kinds[i % 6], "Four-lane carriageway"])
    return rows


def _reports() -> None:
    base = OUT / "Reports" / "Reports"
    intro = ("<h3>Chapter 1 Project overview</h3><p>The Project Highway is the Rampur-Kheda section of NH-927 from existing "
             "Km 12+000 to Km 36+000, a design length of 24.000 km. The project has 3 major bridges, 11 minor bridges and 4 VUP. "
             "The design speed is 100 kmph in plain and rolling terrain. The Project Highway shall conform to the Manual of "
             "Specifications and Standards for Four Laning of Highways, IRC SP:84-2019 (hereinafter referred to as the Manual).</p>")
    geo = ("<h3>Chapter 4 Geometric design</h3><p>All geometric features are designed for 100 kmph. Minimum radius adopted is 360 m. "
           "Service road width is 7.0 m on both sides. The vertical clearance at VUP is 5.5 m. Cl. 2.5 of IRC SP:84-2019 is followed.</p>")
    cite = ("<h3>Chapter 6 Standards</h3><p>Carriageway design follows IRC SP:84-2019 for four laning. The paved shoulder is "
            "designed as per the Manual of Specifications and Standards for Two Laning with Paved Shoulder, IRC SP:73-2018 "
            "(hereinafter referred to as the Manual).</p>")           # E7 odd citation
    _pdf(base / "NH 927 Draft DPR (Main Report).pdf", [(intro, None), (geo, None), (cite, None)])
    pav = ("<h3>Pavement design</h3><p>Pavement for the Rampur-Kheda section of NH-927 from Km 12+000 to Km 36+000 is designed "
           "for 20 msa. Traffic growth rate is 5.0 percent.</p>")
    wrong = ("<p>Design of the Sikar-Fatehpur section of NH-322 from Km 40+000 to Km 52+500 uses a similar structure with "
             "a design length of 12.500 km.</p>")                                                # E9 foreign NH on inner page
    _pdf(base / "NH 927 Pavement Design Report.pdf", [(pav, None), (pav.replace("Traffic growth", "Subgrade CBR 8 percent. Traffic growth"), None), (wrong, None)])


def _schedules() -> None:
    base = OUT / "Technical Schedules (PDF Files)" / "Technical Schedules (PDF Files)"
    a = ("<h3>Schedule A Site</h3><p>The project upgrades NH-927 over a length of 24.050 km (from km 12+000 to km 36+050).</p>"
         )
    _pdf(base / "Schedule A (NH-927).pdf", [(a, (["Structure", "Count"], [["Major bridge", 3], ["Minor bridge", 10], ["VUP", 4]]))])  # E5, E10
    b = ("<h3>Schedule B Scope</h3><p>The design speed shall be 100 kmph. The minimum vertical clearance at VUP shall be 5.5 m. "
         "The width of service road shall be 7.0 m. The minimum radius of horizontal curve shall be 360 m for 100 kmph. "
         "Antiglare screens shall be provided as per IRC SP:84-2019.</p>"
         )
    tb = (["Item", "Width (m)"], [["Service road", 285], ["Median", 4.5]])                                  # E11 unit slip
    _pdf(base / "Schedule B (NH-927).pdf", [(b, tb), (b.replace("Scope", "Scope (contd.)"), tb)])


def _tcs() -> None:
    base = OUT / "Typical Cross Sections" / "Typical Cross Sections"
    rows = _tcs_rows()
    pages = [("<h3>Typical cross section schedule</h3>", (["Sr", "From", "To", "Length (m)", "TCS", "Description"], rows[i:i + 15]))
             for i in (0, 15)]
    _pdf(base / "TCS Schedule NH-927.pdf", pages)


def _xlsx() -> None:
    base = OUT / "PATSC Documents" / "PATSC Documents"
    base.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Abstract"
    ws.append(["Sr. No.", "Description of Items", "Quantity", "Unit", "Rate", "Amount"])
    items = [("Embankment construction", 12000, "Cum", 150), ("Subgrade", 8000, "Cum", 210), ("GSB", 5000, "Cum", 1800),
             ("WMM", 4000, "Cum", 2100), ("DBM", 1500, "Cum", 7200)]
    total = 0
    for i, (d, q, u, r) in enumerate(items, 1):
        amt = q * r
        if i == 3:
            amt = q * r + 90000       # E3 amount != qty x rate
        total += amt
        ws.append([i, d, q, u, r, amt])
    ws.append([None, "Total", None, None, None, total + 250000])   # E4 total != sum
    ws.append([6, "Crash barrier", 900, "m", "#REF!", "#REF!"])      # E12b error cells
    wb.save(base / "Cost Estimate NH-927.xlsx")
    pr = Presentation()
    s = pr.slides.add_slide(pr.slide_layouts[5])
    s.shapes.title.text = "Upgradation of 2-Lane to 4-Lane of Kothar-Lamba Section (Ch. 202+815 to 208+000) of NH-418 in Assam"  # E6
    s2 = pr.slides.add_slide(pr.slide_layouts[5])
    s2.shapes.title.text = "Project: Rampur-Kheda section of NH-927, 24.000 km"
    pr.save(base / "PATSC PPT NH-927.pptx")
    base2 = OUT / "Plan & Profile & Alignment Data" / "Plan & Profile & Alignment Data"
    base2.mkdir(parents=True, exist_ok=True)
    wc = openpyxl.Workbook()
    w = wc.active
    w.title = "Curves"
    w.append(["Curve No", "Chainage", "Radius (m)", "Design speed (km/h)"])
    for i, (ch, r) in enumerate([(13500, 800), (17200, 450), (21000, 300), (26500, 600), (31000, 520)], 1):    # E8 radius 300 at 100
        w.append([i, f"{ch // 1000}+{ch % 1000:03d}", r, 100])
    wc.save(base2 / "Curve Report NH-927.xlsx")


GROUND_TRUTH = [
    {"id": "E1", "what": "TCS stated length differs from To-From (row 8)", "check": "CONT-LEN", "needle": "17+600"},
    {"id": "E2", "what": "TCS gap of 100 m (row 11)", "check": "CONT-GAP", "needle": "19+"},
    {"id": "E3", "what": "Estimate amount differs from qty x rate (GSB)", "check": "ARITH", "needle": "GSB"},
    {"id": "E4", "what": "Estimate total differs from sum of rows", "check": "ARITH", "needle": "Total"},
    {"id": "E5", "what": "End chainage / length 36+050 / 24.050 vs 36+000 / 24.000", "check": "ID-LENGTH", "needle": "24.050"},
    {"id": "E6", "what": "Foreign project title NH-418 on slide 1", "check": "ID-NH", "needle": "NH-418"},
    {"id": "E7", "what": "SP:73 cited against SP:84", "check": "REQ-CODE-REF", "needle": "SP:73"},
    {"id": "E8", "what": "Curve radius 300 m at 100 km/h (rule 360 m)", "check": "CURVE-SPEED|REQ-TABLE", "needle": "300"},
    {"id": "E9", "what": "NH-322 on an inner page of the pavement report", "check": "ID-NH", "needle": "NH-322"},
    {"id": "E10", "what": "Minor bridge count 11 (DPR) vs 10 (Schedule A)", "check": "XDOC", "needle": "inor bridge"},
    {"id": "E11", "what": "Service road width 285 vs 7.0 m", "check": "REQ|OUT", "needle": "285"},
    {"id": "E12", "what": "Error cells #REF! in estimate", "check": "ARITH-ERR", "needle": "#REF!"},
]


def score(db: Path) -> list[tuple[dict, str]]:
    """Match planted errors to findings of the latest run: same check family and the needle in the finding text or quotes."""
    import sqlite3
    con = sqlite3.connect(db)
    rid = con.execute("SELECT run_id FROM runs ORDER BY rowid DESC LIMIT 1").fetchone()[0]
    fs = con.execute("SELECT finding_id, check_id, severity, title || ' ' || description || ' ' || coalesce(observed,'') "
                     "FROM findings WHERE run_id=?", (rid,)).fetchall()
    out = []
    for gt in json.loads((OUT / "ground_truth.json").read_text()):
        hit = None
        for fid, cid, sev, text in fs:
            quotes = " ".join(r[0] or "" for r in con.execute("SELECT quote FROM finding_evidence WHERE finding_id=?", (fid,)))
            if any(cid.startswith(k) for k in gt["check"].split("|")) and gt["needle"].lower() in (text + " " + quotes).lower():
                hit = f"{cid} {sev}"
                break
        out.append((gt, hit or "MISSED"))
    return out


def main() -> None:
    """Write the synthetic project and its ground truth."""
    OUT.mkdir(exist_ok=True)
    _reports()
    _schedules()
    _tcs()
    _xlsx()
    (OUT / "ground_truth.json").write_text(json.dumps(GROUND_TRUTH, indent=1))
    print("written", OUT)


if __name__ == "__main__":
    import sys
    if "--score" in sys.argv:
        res = score(Path("out/synth.sqlite"))
        for gt, r in res:
            print(f"{gt['id']:4} {r:22} {gt['what']}")
        print(f"found {sum(r != 'MISSED' for _, r in res)}/{len(res)}")
    else:
        main()
