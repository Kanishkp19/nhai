"""Fourth synthetic project (NH-48B), written to differ in style: Indian number format, 'Ch.'/'Kms.' wording,
stated lengths in km, 'not less than' rules, number words, spaced highway numbers. Run once, score reported untuned.

Run: python -m dpr.eval.synth4 ; pipeline on data_synth4 --db out/synth4.sqlite ; python -m dpr.eval.synth4 --score
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import openpyxl
from pptx import Presentation

from dpr.eval import synth

OUT = Path("data_synth4")
synth.TITLE = ("Strengthening and Four Laning of Palanpur-Deesa Section from Km 52+000 to Km 76+200 of NH 48B "
               "on Hybrid Annuity Mode in the State of Gujarat")


def _f(m: int) -> str:
    return f"{m // 1000}+{m % 1000:03d}"


def _tcs() -> None:
    cuts = [52000 + i * 1006 for i in range(25)]
    cuts[-1] = 76200
    rows = []
    for i in range(24):
        a, b = cuts[i], cuts[i + 1]
        km = round((b - a) / 1000, 3)
        if i == 6:
            km = round(km + 0.1, 3)                                  # H1 stated length (km) differs from To-From
        if i == 14:
            a -= 150                                                  # H2 overlap
        rows.append([i + 1, _f(a), _f(b), f"{km:.3f}", f"Typical Section {i % 3 + 1}"])
    head = ["Sl. No.", "From Ch. (Km)", "To Ch. (Km)", "Length (Km)", "Cross Section"]
    synth._pdf(OUT / "Typical Cross Sections" / "Typical Cross Sections" / "Cross Section Index NH-48B.pdf",
               [("<h3>Index of typical cross sections</h3>", (head, rows[i:i + 12])) for i in (0, 12)])


def _reports() -> None:
    base = OUT / "Reports" / "Reports"
    p1 = ("<h3>Executive summary</h3><p>NH 48B between Ch. 52+000 and Ch. 76+200 (24.2 Kms.) is being strengthened and four-laned. "
          "The corridor has twelve minor bridges and nine major bridges.</p>")                                 # H6 words vs table 11
    p2 = ("<h3>Reference</h3><p>For traffic comparison, the Mehsana-Visnagar link of NH 48 was studied from Ch. 10+000 to Ch. 30+000 "
          "(20.0 Kms.).</p>")                                                                                 # H5 foreign NH
    p3 = ("<h3>Geometric design</h3><p>The design speed of 80 kmph is adopted. The paved shoulder provided is 1.5 m wide "
          "on the main carriageway.</p>")                                                                     # H7 vs rule 2.5
    synth._pdf(base / "NH 48B Detailed Project Report.pdf", [(p1, None), (p2, None), (p3, None)])


def _schedules() -> None:
    base = OUT / "Technical Schedules (PDF Files)" / "Technical Schedules (PDF Files)"
    a = "<h3>Schedule A - Project site</h3><p>The Project Highway extends from Ch. 52+000 to Ch. 76+500, a length of 24.5 Kms.</p>"   # H4
    synth._pdf(base / "Schedule A NH-48B.pdf", [(a, (["Structure type", "Total Nos."], [["Major bridges", 9], ["Minor bridges", 11]]))])  # H6
    b = ("<h3>Schedule B - Specifications</h3><p>The width of paved shoulder shall not be less than 2.5 m on either side. "
         "Horizontal curves shall have a minimum radius of 240 m where the design speed is 80 kmph.</p>")
    synth._pdf(base / "Schedule B NH-48B.pdf", [(b, (["Item", "Value"], [["Design speed (kmph)", 80], ["Lane width (m)", 3.5]]))])


def _xlsx() -> None:
    base = OUT / "PATSC Documents" / "PATSC Documents"
    base.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "BOQ"
    ws.append(["S.No.", "Item of work", "Qty.", "Unit", "Rate (Rs.)", "Amount (Rs.)"])
    for i, (d, q, u, r, amt) in enumerate([("Excavation in soil", 40000, "Cum", 150, 6000000), ("GSB", 12000, "Cum", 1500, 18000000),
                                           ("WMM", 9000, "Cum", 1800, 17200000), ("DBM", 3000, "Cum", 7000, 21000000)], 1):
        ws.append([i, d, q, u, r, amt])                                                                       # H3 row 3 (16,200,000)
    ws.append([None, "Total", None, None, None, 62200000])                                                
    wb.save(base / "BOQ NH-48B.xlsx")
    pr = Presentation()
    s = pr.slides.add_slide(pr.slide_layouts[5])
    s.shapes.title.text = "Palanpur-Deesa Section of NH 48B - Four Laning"
    pr.save(base / "Project Presentation NH-48B.pptx")
    b2 = OUT / "Plan & Profile & Alignment Data" / "Plan & Profile & Alignment Data"
    b2.mkdir(parents=True, exist_ok=True)
    wc = openpyxl.Workbook()
    w = wc.active
    w.title = "HIP data"
    w.append(["HIP No.", "Ch.", "Deflection angle", "Radius of curve (m)", "Design speed (kmph)"])
    for i, (ch, ang, r, v) in enumerate([(54000, 12, 700, 80), (60500, 25, 150, 80), (66000, 18, 400, 80), (71000, 30, 260, 80)], 1):
        w.append([i, _f(ch), ang, r, v])                                                                       # H8 HIP 2 radius 150 at 80
    wc.save(b2 / "HIP Schedule NH-48B.xlsx")


GROUND_TRUTH = [
    {"id": "H1", "what": "Stated length (km) differs from To-From", "check": "CONT-LEN", "needle": "58+"},
    {"id": "H2", "what": "Cross section rows overlap by 150 m", "check": "CONT-OVERLAP", "needle": "65+"},
    {"id": "H3", "what": "BOQ amount differs from qty x rate (WMM)", "check": "ARITH", "needle": "WMM"},
    {"id": "H4", "what": "Project end 76+200 vs 76+500 (24.2 vs 24.5 Kms.)", "check": "ID-LENGTH|CH-EXTENT", "needle": "76+"},
    {"id": "H5", "what": "Foreign NH 48 (spaced) on page 2", "check": "ID-NH", "needle": "NH-48"},
    {"id": "H6", "what": "Minor bridges twelve (words) vs 11 (table)", "check": "XDOC", "needle": "inor bridge"},
    {"id": "H7", "what": "Paved shoulder 1.5 m vs 'not less than 2.5 m'", "check": "REQ", "needle": "1.5"},
    {"id": "H8", "what": "HIP 2 radius 150 m at 80 kmph (min 240)", "check": "CURVE|REQ", "needle": "150"},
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
        res = synth.score(Path("out/synth4.sqlite"))
        for gt, r in res:
            print(f"{gt['id']:4} {r:24} {gt['what']}")
        print(f"found {sum(r != 'MISSED' for _, r in res)}/{len(res)}")
    else:
        main()
