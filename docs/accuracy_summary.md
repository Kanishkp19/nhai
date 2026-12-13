# Accuracy summary (regression test, not a benchmark)

12 self-authored seeded errors (4 length changes, 4 shifted chainages, 4 inflated amounts). Reports: `accuracy.md` (no LLM), `accuracy_llm.md` (LLM on).

| Path | TP | FN | FP | Precision | Recall | Run time |
|---|---|---|---|---|---|---|
| No LLM (re-run 14 Dec 2026) | 8 | 4 | 0 | 1.00 | 0.67 | ~59 s |
| LLM on (recorded 13 Dec, warm cache; not re-run, free quota spent) | 8 | 4 | 1 | 0.89 | 0.67 | ~224 s |

- The 14 Dec re-run reports 0 false positives where the 13 Dec runs reported 1. A range-table crash on ragged PDF tables was fixed in between (the injector's rewritten PDFs triggered it); we did not trace the earlier false positive, so treat 1.00 as one observation.
- The LLM stages add no seeded-error detections: the seeds target deterministic checks (continuity, arithmetic). The LLM adds value on ground-truth items (rules, cross-document values), not here.
- Scoring fix: a finding is pre-existing if the same check fires at the same evidence locations in the baseline run. Matching on title gave false "new" findings because LLM wording changes between runs (FP 20 -> 1).
- The 4 missed seeds are all "length" edits in the TCS schedule PDF. Cause: the injector's redact-and-reinsert moves the new number to the end of the text layer, so the table row loses its length column on re-ingest. This is an injector limitation, not a detector failure: `CONT-LEN` fires on 5 natural length mismatches in the real data. Fix would be seeding in an XLSX or prose.
- LLM grounding: 1,334 facts kept, 53 dropped for quotes that did not verify (3.8%) in run `run-d6431e33`; full run 157 s with a warm cache, a cold run is much longer.
- Gemini: usage is limited by a 250 requests/day cap per key, not per hour; HTTP 503 overload is retried and the second key / Groq take over automatically.

## Re-verified on 14 Dec 2026
- Unit tests: 31 pass. Integration tests on the real package: 7 pass (about 39 minutes from an empty database, mostly OCR and the table model on scanned pages).
- Invented projects, deterministic path only: 9/12, 5/9, 6/10, 4/8 (24 of 39, 62%). The AI-on scores in `generalisation_test.md` were recorded earlier and could not be repeated that day (Gemini HTTP 429, free quota spent).
