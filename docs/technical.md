# Technical documentation

## Architecture
ingest (PDF/XLSX/PPTX/KMZ -> pages, tables, facts in SQLite + FTS5) -> deterministic extraction (range tables, key=value callouts, identity,
label/value tables) -> optional LLM facts + entity resolution + requirement learning -> validators (pure functions `check_x(store) -> [RawIssue]`)
-> grounding gate -> severity policy -> wording (template, or LLM with a numbers-supported guard) -> findings -> Next.js UI / XLSX / HTML / PDF.
Code: `dpr/`, API: `dpr/api.py`, UI: `web/` (Next.js), constants: `config/settings.py`, severity: `config/severity_policy.json`.

## Principles and controls
1. No hard-coded road rules: code holds only generic logic (interval arithmetic, sums, qty x rate, robust z, comparison).
2. Maths in code; the LLM only proposes what to compare.
3. Grounding: every Evidence quote is re-found in the stored page/cell text (whitespace/dash-normalised). Ungrounded evidence is dropped and logged.
4. Officer in the loop: every finding carries `FOR OFFICER REVIEW`; learned rules are verified/unverified until approved; unapproved rules cap findings at Advisory.
5. Degrades gracefully: without keys the deterministic checks run end-to-end (about 90 s on the sample after ingest).

## Ingestion
PDF via PyMuPDF with per-page try/except; tables via `find_tables` (header rows merged, wrapped rows merged, page-split tables concatenated);
drawing-heavy PDFs (> 150 kB/page) skip table extraction; XLSX values via openpyxl (formulas read on demand); PPTX text in reading order; KMZ placemarks named by chainage.

## Validators (check ids)
CONT-GAP/OVERLAP (partition tables only), CONT-LEN/TOTAL (only when the length column agrees with To-From for >= 60% of rows), CONT-MERGE;
CH-EXTENT, CH-SYSTEMS, CH-KML-STEP; ID-NH (foreign project claim line, junction references excluded), ID-SEGMENT, ID-LENGTH;
ARITH-SUM (formulas recomputed), ARITH-TOTAL (total rows), ARITH-QxR, ARITH-ERR; COMP-EMPTY, COMP-NUMBERING; XDOC-VALUE (counts with one canonical key);
OUT-COL (robust z + ratio, chainage-keyed tables only); DUP-ITEM; REQ-CHECK / REQ-STRETCH (learned requirements, generic parameters must also match the rule's subject);
REQ-TABLE (conditional rules applied row by row to tables, columns mapped by DSPy); XDOC-COUNT (structure counts from prose and tables across documents).

## Requirement learning
Pass A (clause-first) and pass B (parameter-first, reversed page order) run independently; a deterministic match on parameter tokens, value and operator family
gives `verified`, otherwise `unverified`. Clause text must pass the quote check, and the claimed value must appear in its own clause (third check; otherwise downgraded to `unverified`). Officer approval makes a rule count at policy severity; clause hashes are reused.

## Optional AI layers
LangExtract reads structure counts and project start/end/length from sentences (each with an exact quote, cached on disk); DSPy maps table headers to rule parameters
(cached, 40 calls per run); Docling reads tables on scanned pages. A local Ollama model can replace the cloud providers (`OLLAMA_MODEL`). All are optional.

## Accuracy
See `docs/accuracy.md` (seeded errors), `docs/accuracy_summary.md` and `docs/generalisation_test.md` (four invented projects; first-run scores are the honest ones). The seeded set is small and self-authored.

## Limitations
Drawings are text-layer only (no geometry); OCR text is noisy (OCR-only findings are capped at Advisory); entity resolution without an LLM is a token/acronym heuristic;
rule-versus-table checks depend on the AI reading the rule correctly, and on an officer approving it before it can raise severity; a new project's first-run score on invented data was about 65-70% before fixes (see generalisation_test.md);
PDF-rewriting used by the injector can break table grids (length-change seeds are missed); some checks need the LLM stages and approved rules; free-tier quotas apply.

## Future work
Vector parsing of drawings, versioned IRC code library, chainage-equation solver, table-structure models, multi-officer audit trail, PMIS integration, on-prem LLM.
