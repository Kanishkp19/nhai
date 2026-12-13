"""Third synthetic project (NH-731), written AFTER the wording fixes and never tuned on: a fresh blind test.

Run: python -m dpr.eval.synth3 ; pipeline on data_synth3 --db out/synth3.sqlite ; python -m dpr.eval.synth3 --score
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import openpyxl
from pptx import Presentation

from dpr.eval import synth

OUT = Path("data_synth3")
synth.TITLE = ("Widening to Four Lanes of Kota-Bundi Stretch (Design Ch. 15+200 to Design Ch. 41+600) of NH-731 "
               "under BOT (Toll) Mode in the State of Rajasthan")


def _f(m: int) -> str:
    return f"{m // 1000}+{m % 1000:03d}"


def _tcs() -> None:
    cuts = [15200 + i * 880 for i in range(31)]
    cuts[-1] = 41600
    rows = []
    for i in range(30):
        a, b = cuts[i], cuts[i + 1]
        d = b - a
        if i == 9:
            d += 40                              # G2
        if i == 17:
            a += 200                             # G1 gap
        rows.append([i + 1, _f(a), _f(b), d, f"Type-{i % 4 + 1}"])
    head = ["Sl.", "Chainage From", "Chainage To", "Distance (m)", "Section Type"]
    synth._pdf(OUT / "Typical Cross Sections" / "Typical Cross Sections" / "Cross sections NH-731.pdf",
               [("<h3>Section schedule</h3>", (head, rows[i:i + 15])) for i in (0, 15)])


def _reports() -> None:
    base = OUT / "Reports" / "Reports"
    p1 = ("<h3>Summary</h3><p>The 26.4 km stretch between Ch. 15+200 and Ch. 41+600 of NH-731 is widened to four lanes. "
          "The project includes eleven minor bridges and 2 major bridges. The Project Highway shall follow the Manual of "
          "Specifications and Standards for Four Laning of Highways, IRC:SP:84-2019 (hereinafter referred to as the Manual).</p>")
    p2 = ("<h3>Design basis</h3><p>The design speed is 80 kmph throughout. Horizontal curves have a radius of at least 360 m "
          "where the design speed is 100 kmph. The Manual of Specifications and Standards for Two Laning with Paved Shoulder, "
          "IRC:SP:73-2018 (hereinafter referred to as the Manual) governs the shoulders.</p>")
    p3 = ("<h3>Comparable corridor</h3><p>Data from the Jaipur-Ajmer corridor of NH-52, Km 100+000 to Km 126+000, "
          "a length of 26.000 km, was reviewed.</p>")                                                            # G5
    synth._pdf(base / "NH 731 DPR Main Report.pdf", [(p1, None), (p2, None), (p3, None)])


def _schedules() -> None:
    base = OUT / "Technical Schedules (PDF Files)" / "Technical Schedules (PDF Files)"
    a = "<h3>Schedule A</h3><p>The Project Highway has a total length of 26.0 km between Ch. 15+200 and Ch. 41+200.</p>"   # G6
    synth._pdf(base / "Schedule A NH-731.pdf", [(a, (["Structure", "Nos."], [["Major Bridges (Nos.)", 2], ["Minor Bridges (Nos.)", 10]]))])  # G7
    b = ("<h3>Schedule B</h3><p>The design speed shall be 100 kmph. The minimum radius of horizontal curve shall be 360 m "
         "for a design speed of 100 kmph.</p>")
    synth._pdf(base / "Schedule B NH-731.pdf", [(b, (["Item", "Width (m)"], [["Service road", 7.0], ["Median", 4.5]]))])


def _xlsx() -> None:
    base = OUT / "PATSC Documents" / "PATSC Documents"
    base.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Estimate"
    ws.append(["Sr. No.", "Description of Items", "Quantity", "Unit", "Rate", "Amount"])
    for i, row in enumerate([("Clearing and grubbing", 90, "Ha", 40000, 3600000), ("Subgrade", 15000, "Cum", 200, 3000000),
                             ("Granular sub-base", 7000, "Cum", 1600, 11800000), ("Dense bituminous macadam", 2500, "Cum", 7000, 17500000)], 1):
        ws.append([i, *row])                                                                                        # G3 row 3
    ws.append([None, "Total", None, None, None, 36000000])                                                          # G4 (sum 35,900,000)
    wb.save(base / "Estimate NH-731.xlsx")
    pr = Presentation()
    s = pr.slides.add_slide(pr.slide_layouts[5])
    s.shapes.title.text = "Widening of Kota-Bundi Stretch of NH-731 to Four Lanes"
    pr.save(base / "Presentation NH-731.pptx")
    b2 = OUT / "Plan & Profile & Alignment Data" / "Plan & Profile & Alignment Data"
    b2.mkdir(parents=True, exist_ok=True)
    wc = openpyxl.Workbook()
    w = wc.active
    w.title = "Curve list"
    w.append(["No.", "Start chainage", "Radius of curvature (m)", "Speed (kmph)"])
    for i, (ch, r, v) in enumerate([(17000, 800, 100), (21500, 200, 100), (26000, 450, 100), (30000, 120, 60), (36000, 650, 100)], 1):
        w.append([i, _f(ch), r, v])                                                                                 # G8 row 2
    wc.save(b2 / "Curves NH-731.xlsx")


GROUND_TRUTH = [
    {"id": "G1", "what": "TCS gap of 200 m", "check": "CONT-GAP", "needle": "200"},
    {"id": "G2", "what": "TCS stated distance differs from To-From", "check": "CONT-LEN", "needle": "24+"},
    {"id": "G3", "what": "Estimate amount differs from qty x rate", "check": "ARITH", "needle": "Granular"},
    {"id": "G4", "what": "Estimate total differs from the sum", "check": "ARITH", "needle": "Total"},
    {"id": "G5", "what": "Foreign NH-52 on page 3", "check": "ID-NH", "needle": "NH-52"},
    {"id": "G6", "what": "End chainage 41+600 vs 41+200 / 26.4 vs 26.0 km", "check": "ID-LENGTH|CH-EXTENT", "needle": "41+"},
    {"id": "G7", "what": "Minor bridges eleven (words) vs 10 (table)", "check": "XDOC", "needle": "inor bridge"},
    {"id": "G8", "what": "Curve 2 radius 200 m at 100 kmph (min 360)", "check": "CURVE|REQ", "needle": "200"},
    {"id": "G9", "what": "Design speed 80 kmph stated vs rule 100", "check": "REQ", "needle": "80"},
    {"id": "G10", "what": "Two IRC SP numbers bound to the Manual", "check": "REQ-CODE-REF", "needle": "SP"},
]


def main() -> None:
    """Write the project and ground truth."""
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
        res = synth.score(Path("out/synth3.sqlite"))
        for gt, r in res:
            print(f"{gt['id']:4} {r:24} {gt['what']}")
        print(f"found {sum(r != 'MISSED' for _, r in res)}/{len(res)}")
    else:
        main()
