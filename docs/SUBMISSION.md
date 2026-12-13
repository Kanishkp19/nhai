# NHAI Hackathon 8.0: submission checklist (deadline 14.12.2026, 11:00 AM)

| Required item (from the public notice) | Where it is |
|---|---|
| 1. Concept note: solution, method, stack, intended use | `docs/concept_note.md` |
| 2. Demonstration of the working prototype (technical schedule validation and cross-document checks) | `python -m dpr.api` + `cd web && npm run dev`; script in `docs/demo_script.md` |
| 3. Sample outputs with source references and evidence | `docs/sample_outputs/` (synthetic project NH-48B: XLSX, HTML, PDF). Outputs on the NHAI sample data can be regenerated from the Export page; they contain confidential material, so send them to NHAI only |
| 4. Technical documentation: architecture, validation logic, accuracy, limitations, further development | `docs/technical.md`, `docs/accuracy_summary.md`, `docs/generalisation_test.md` |
| 5. Source code with documentation | this repository, `README.md` |

Evaluation: innovation 30, feasibility 30, scalability and sustainability 20, presentation and documentation 20. Slides: `docs/slides_outline.md`.

Notice requirements and how we meet them:
- every observation links to document, page, table or cell, the extracted value and the requirement relied on, with a suggested action: yes;
- severity Critical, Major, Minor, Advisory: yes (`config/severity_policy.json`);
- only content supported by the source (every quote is re-verified, ungrounded LLM output is dropped): yes;
- assists the officer, all findings marked for review: yes (banner on every page, rules need approval to raise severity).

Not to be published: the sample DPR material, `data/`, `source/`, `out/`, `.env` (all git-ignored).
