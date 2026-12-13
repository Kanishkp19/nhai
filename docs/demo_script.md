# Demo script (6 min)
1. (30 s) Problem: ~10 documents, 700+ pages, manual review. We raise evidence-linked observations for the officer.
2. (60 s) Overview: run the no-LLM pipeline (warm DB), KPI tiles by severity, banner FOR OFFICER REVIEW, per-check counts (zeros shown as "checked, OK").
3. (90 s) Findings -> Critical ID-NH (foreign project title on PPTX slide 1) -> Evidence page with the highlighted quote. Then CH-SYSTEMS: Schedule A p2, DPR p9/p10, TCS schedule, KMZ.
4. (60 s) OUT-COL 285 vs 7.5 in the Sch B service-road table; TCS continuity passes (no CONT findings on the TCS schedule); ARITH-ERR sheets.
5. (60 s) Rules page (needs keys): verbatim clause, pass A vs pass B, Approve; rerun: compliance applies; unapproved stays Advisory.
6. (30 s) docs/accuracy.md seeded-error table; export XLSX/HTML/PDF.
7. (30 s) Scale: drop a new DPR folder and code PDFs; approved rules are reused.
8. Latest LLM run (run-a38ecacd): 2 Critical, 26 Major, 68 Minor and 19 Advisory findings (was 165 Advisory before wrong-element rule matches were removed); 25 verified rules from dual-pass agreement; the TCS schedule yields 130 LLM facts via the page-by-page retry. Quote verification drops ungrounded LLM facts (about 31 of 281 on the pavement report).
