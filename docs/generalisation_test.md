# Generalisation test on a second, synthetic project (NH-927)

Purpose: show the tool works on a project it was not built on. The package (`python -m dpr.eval.synth`) is invented:
different NH number, chainages (12+000 to 36+000), structure counts, schedule layout, estimate and curve report.
It is not derived from the confidential NHAI sample, so it can be shared. Score it with `python -m dpr.eval.synth --score`
after `python -m dpr.pipeline --data data_synth --db out/synth.sqlite`.

12 errors were planted. Result with the LLM stages on, first version of the tool: 10 of 12 found; after adding LangExtract (prose counts), DSPy column mapping and a fact-based count check: 12 of 12. That 12/12 is **not an independent result**, because the tool was tuned after seeing the two misses (about 25 s for the whole run, 13 findings).

| ID | Planted error | Result |
|---|---|---|
| E1 | TCS stated length differs from To-From | Found (CONT-LEN) |
| E2 | 100 m gap in the TCS schedule | Found (CONT-GAP) |
| E3 | Estimate amount is not qty x rate | Found (ARITH-QxR) |
| E4 | Estimate total is not the sum of rows | Found (ARITH-TOTAL) |
| E5 | End chainage and length 36+050 / 24.050 vs 36+000 / 24.000 | Found (ID-LENGTH, CH-EXTENT) |
| E6 | Foreign project (NH-418) on slide 1 | Found, Critical |
| E7 | Two different IRC SP numbers bound to "the Manual" | Found (REQ-CODE-REF) |
| E8 | Curve radius 300 m at 100 km/h | **Missed** |
| E9 | Foreign NH-322 on an inner page of the pavement report | Found, Major |
| E10 | Minor bridges 11 in the DPR text vs 10 in Schedule A | **Missed** |
| E11 | Service road width 285 vs 7.0 m | Found, but only as Advisory (rule-based) |
| E12 | #REF! cells in the estimate | Found |

## What the misses tell us (limitations)
- **E8:** the curve check expects a table with "Design speed" and "Minimum radius" columns, as in the sample. A report with other
  column names is not checked. Fix: take the speed-to-radius rule from Schedule B and test each curve against it.
- **E10:** a count written in prose ("11 minor bridges") is not extracted as a fact, so it is never compared with the table.
  Fix: a prompt for counts in running text.
- **E7 is pattern-specific:** it fires on the wording "referred to as the Manual". Other phrasing would be missed.
- **E11 is only Advisory** because the rule has not been approved by an officer; approval raises it.
- Two CONT-LEN findings were raised for E1/E2: the second (20+100-20+800) is a knock-on of the 100 m gap, not an independent error.

This is a regression test by the authors, not an independent benchmark.

## Blind test: second synthetic project (NH-611)
`python -m dpr.eval.synth2` writes a different invented project (different numbers, sentence wording, column names such as
"R (m)" and "V (km/h)", different errors). It was run once and the score reported without tuning the tool.

**Result: 6 of 9 found.**

| ID | Planted error | Result |
|---|---|---|
| F1 | TCS rows overlap by 100 m | Found |
| F2 | TCS stated length differs from To-From | Missed (not investigated yet) |
| F3 | BOQ amount differs from qty x rate | Found |
| F4 | BOQ total differs from the sum | Found |
| F5 | Foreign NH-205 on page 3 | Found |
| F6 | Project end 41+500 vs 41+800 and length 33.000 vs 33.300 km | Missed |
| F7 | Minor bridges 12 (sentence) vs 13 (table) | Found |
| F8 | Curve radius 250 m at 100 km/h | Missed: the column "R (m)" shares no word with "radius", so the pre-filter before the DSPy mapper rejects the table |
| F9 | Vertical clearance 4.8 m vs 5.5 m | Found, Advisory (rule not yet approved) |

One finding looks like a false positive: "Service road width requirement violation" although the table says 7.0 m (not investigated).

Honest reading: the tool generalises to a new project for arithmetic, schedule continuity, foreign project numbers and counts,
and is weaker where checks depend on wording or column names. Next steps: let the DSPy mapper see every candidate table
instead of pre-filtering on shared words, and make the project-length check less dependent on phrasing.

## After the wording fixes (13 Dec evening)
Fixes made after the NH-611 blind test:
- Length column found by its numbers (equals To-From), not by the word "length" (fixes F2).
- DSPy column mapping now sees every numeric table (cached on disk, 40-call cap, falls through to Gemini key 2, failures never cached) (fixes F8).
- LangExtract reads project start, end and length from any sentence (fixes F6).
- Prose counts accept number words ("eleven") and "Nos." units when the row holds one number.
- Short rule documents (1-3 pages) can feed the rule extractor; unconditional-looking unverified conditional rules are checked as Advisory.
- Daily-quota 429s switch provider immediately instead of retrying.

| Project | Score | Note |
|---|---|---|
| NH-927 | 12/12 | tuned on |
| NH-611 | 9/9 | misses fixed after seeing them, so no longer blind |
| NH-731 | 10/10 | first run 7/10; the 3 misses were then fixed, so also no longer blind |
| Real sample data | no change | same 261 findings as before, 0 new non-Advisory |

Honest reading: each new project exposed 2-3 wording-dependent misses; the fixes are general (meaning-based) rather than
per-project, but a further blind project is the only true test.

## Gap-fix round (13 Dec night) and the fourth, untuned project
What changed, and why (research notes: claim-level verification, Docling OCR docs, Gemini structured-output docs):
- **Wrong-element rule matches fixed.** A generic rule parameter ("width", "speed") now has to match the rule's own subject
  ("service road"), so the Median row no longer violates the service-road rule. On the real data this removed about 150
  noise matches (e.g. dowel-bar diameter vs water-spout diameter); a sample of the removed ones was all wrong matches.
- **Third rule check.** A rule the two passes agree on is downgraded to "unverified" unless its value is written in its own clause.
- **Scanned PDFs are now read.** OCR (Tesseract) existed but was never called; it now runs for image-only pages. Tables on scans
  are read by Docling (TableFormer), whose rows are appended to the page text so every quote stays verifiable.
  Findings that rest only on OCR text are capped at Advisory, with a note to check the original page.
  Test: a skewed, noisy, rasterised copy of the NH-731 schedule gave back the planted gap and stated-length errors
  plus two OCR digit-misread findings (Advisory).
- **Optional libraries** (LangExtract, DSPy, Docling) are listed in `requirements-optional.txt`; the tool runs without them.
- **Optional local fallback:** `OLLAMA_MODEL=gemma4:e4b` lets the pipeline run with no cloud key at all.

**NH-48B (fourth project, written after the fixes, never tuned on): 8 of 8 found on the first run.**
It used new styles: "Ch." / "Kms." wording, stated lengths in km, a spaced highway number ("NH 48"), "shall not be less than" rules,
and a number word for a count. Re-runs of the other three projects: 12/12, 9/9, 10/10 (not blind, see above).

**Local-only run:** with no cloud key and `OLLAMA_MODEL=gemma4:e4b` the NH-731 project scored 7/10 in 17 minutes (G6, G7, G8 need the Gemini-only LangExtract/DSPy layers). A usable fallback, not a replacement.

Not done: Gemini response-schema enforcement (the JSON validator with one repair retry stays), and hand-checking every real finding.

**Real data after the gap fixes:** Critical 2, Major 26, Minor 68 (same counts as before; only the wording of some titles differs because
Gemini quota ran out and templates were used), Advisory 165 -> 19. The drop is the wrong-element rule matches removed above.
