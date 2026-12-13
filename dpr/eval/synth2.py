"""Blind second synthetic project (NH-611). Different numbers, wording and column names from NH-927 (dpr.eval.synth).

Used as a BLIND test: run it once, report the score, and do not tune the tool to it before reporting.
Run: python -m dpr.eval.synth2 ; then the pipeline on data_synth2 ; then python -m dpr.eval.synth2 --score
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import openpyxl
from pptx import Presentation

from dpr.eval import synth

OUT = Path("data_synth2")
synth.TITLE = ("Four Laning of Sirohi-Pali Section (Design Ch. 8+500 to Design Ch. 41+500) of NH-611 "
               "on EPC Mode in the State of Rajasthan")


def _fmt(m: int) -> str:
    return f"{m // 1000}+{m % 1000:03d}"


def _tcs() -> None:
    cuts = [8500 + i * 1100 for i in range(31)]
    rows = []
    for i in range(30):
        a, b = cuts[i], cuts[i + 1]
        length = b - a
        if i == 5:
            length -= 60                       # F2 stated length differs
        if i == 12:
            a -= 100                           # F1 overlap with previous row
        rows.append([i + 1, _fmt(a), _fmt(b), length, f"TCS-{i % 5 + 1}", "Divided carriageway"])
    head = ["S.No", "Start Km", "End Km", "Len. (m)", "Cross-section", "Remarks"]
    pages = [("<h3>Cross section schedule</h3>", (head, rows[i:i + 15])) for i in (0, 15)]
    synth._pdf(OUT / "Typical Cross Sections" / "Typical Cross Sections" / "TCS NH-611.pdf", pages)


def _reports() -> None:
    base = OUT / "Reports" / "Reports"
    p1 = ("<h3>1. Introduction</h3><p>This report covers the Sirohi-Pali section of NH-611, Km 8+500 to Km 41+500, "
          "33.000 km long. A total of 12 minor bridges, 2 major bridges and 5 vehicular underpasses are proposed. "
          "The project highway conforms to the Manual of Specifications and Standards for Four Laning of Highways, "
          "IRC SP:84-2019 (hereinafter referred to as the Manual).</p>")
    p2 = ("<h3>2. Design standards</h3><p>The design speed adopted is 100 kmph. A vertical clearance of 4.8 m is provided at each "
          "vehicular underpass. Horizontal curves use a minimum radius of 360 m.</p>")                       # F9
    p3 = ("<h3>3. Reference corridor</h3><p>The Hosur-Krishnagiri section of NH-205 from Km 10+000 to Km 22+000, a length of "
          "12.000 km, was used as a reference corridor.</p>")                                               # F5
    synth._pdf(base / "NH 611 Draft DPR.pdf", [(p1, None), (p2, None), (p3, None)])


def _schedules() -> None:
    base = OUT / "Technical Schedules (PDF Files)" / "Technical Schedules (PDF Files)"
    a = ("<h3>Schedule A</h3><p>The project is 33.300 km long, from km 8+500 to km 41+800.</p>")                 # F6
    synth._pdf(base / "Schedule A NH-611.pdf",
               [(a, (["Structure", "Nos."], [["Major Bridges (Nos.)", 2], ["Minor Bridges (Nos.)", 13], ["VUP (Nos.)", 5]]))])   # F7
    b = ("<h3>Schedule B</h3><p>The design speed shall be 100 kmph. The minimum vertical clearance at vehicular underpass "
         "shall be 5.5 m. The minimum radius of horizontal curve shall be 360 m for a design speed of 100 kmph. "
         "The width of service road shall be 7.0 m.</p>")
    synth._pdf(base / "Schedule B NH-611.pdf", [(b, (["Item", "Width (m)"], [["Service road", 7.0], ["Median", 4.5]]))])


def _xlsx() -> None:
    base = OUT / "PATSC Documents" / "PATSC Documents"
    base.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "BOQ"
    ws.append(["Sr. No.", "Description of Items", "Quantity", "Unit", "Rate", "Amount"])
    rows = [("Earthwork in excavation", 20000, "Cum", 120, 2400000), ("Granular sub-base", 6000, "Cum", 1700, 10200000),
            ("Wet mix macadam", 4500, "Cum", 2000, 9500000), ("Bituminous concrete", 1200, "Cum", 8000, 9600000)]   # F3 on row 3
    for i, (d, q, u, r, amt) in enumerate(rows, 1):
        ws.append([i, d, q, u, r, amt])
    ws.append([None, "Grand Total", None, None, None, 31000000])                                                   # F4 (sum 31,700,000)
    wb.save(base / "Cost Estimate NH-611.xlsx")
    pr = Presentation()
    s = pr.slides.add_slide(pr.slide_layouts[5])
    s.shapes.title.text = "Four Laning of Sirohi-Pali Section of NH-611, 33.000 km"
    pr.save(base / "PATSC PPT NH-611.pptx")
    b2 = OUT / "Plan & Profile & Alignment Data" / "Plan & Profile & Alignment Data"
    b2.mkdir(parents=True, exist_ok=True)
    wc = openpyxl.Workbook()
    w = wc.active
    w.title = "Horizontal curves"
    w.append(["Curve ID", "PI chainage", "R (m)", "V (km/h)"])
    for i, (ch, r, v) in enumerate([(10200, 900, 100), (15800, 250, 100), (22000, 500, 100), (27500, 150, 80), (33000, 700, 100)], 1):
        w.append([f"C{i}", _fmt(ch), r, v])                                  # F8: C2 radius 250 at 100 km/h
    wc.save(b2 / "Curve data NH-611.xlsx")


GROUND_TRUTH = [
    {"id": "F1", "what": "TCS rows overlap by 100 m", "check": "CONT", "needle": "20+"},
    {"id": "F2", "what": "TCS stated length differs from To-From", "check": "CONT-LEN", "needle": "14+000"},
    {"id": "F3", "what": "BOQ amount differs from qty x rate", "check": "ARITH", "needle": "Wet mix"},
    {"id": "F4", "what": "BOQ total differs from the sum", "check": "ARITH", "needle": "Grand Total"},
    {"id": "F5", "what": "Foreign NH-205 on page 3 of the DPR", "check": "ID-NH", "needle": "NH-205"},
    {"id": "F6", "what": "Project end 41+500 vs 41+800 and 33.000 vs 33.300 km", "check": "ID-LENGTH|CH-EXTENT", "needle": "41+"},
    {"id": "F7", "what": "Minor bridges 12 (text) vs 13 (Schedule A)", "check": "XDOC", "needle": "inor bridge"},
    {"id": "F8", "what": "Curve C2 radius 250 m at 100 km/h (min 360)", "check": "CURVE|REQ", "needle": "250"},
    {"id": "F9", "what": "VUP clearance 4.8 m vs required 5.5 m", "check": "REQ", "needle": "4.8"},
]


def main() -> None:
    """Write the blind project and its ground truth."""
    OUT.mkdir(exist_ok=True)
    _tcs()
    _reports()
    _schedules()
    _xlsx()
    (OUT / "ground_truth.json").write_text(json.dumps(GROUND_TRUTH, indent=1))
    print("written", OUT)


if __name__ == "__main__":
    if "--score" in sys.argv:
        synth.OUT = OUT
        res = synth.score(Path("out/synth2.sqlite"))
        for gt, r in res:
            print(f"{gt['id']:4} {r:24} {gt['what']}")
        print(f"found {sum(r != 'MISSED' for _, r in res)}/{len(res)}")
    else:
        main()
