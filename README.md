# DPR Review Assistant

> Built for **NHAI Hackathon 8.0**. Reads a Detailed Project Report (DPR) package, cross-checks it, and raises
> **evidence-linked observations for the reviewing officer**. Nothing is auto-approved: every finding is marked *FOR OFFICER REVIEW*.

A DPR is around ten documents and 700+ pages (PDF, Excel, PowerPoint, KMZ). Reviewers cross-check chainages, lengths, structure counts,
estimates and code clauses by hand, and inconsistencies slip through. This tool does that cross-checking and shows its work.

**Three rules the design follows**

1. **No hard-coded road rules.** Requirements are learned from the documents (two independent AI passes must agree, and an officer approves).
2. **The maths is plain code.** Sums, quantity x rate, chainage gaps, comparisons are Python. The AI only proposes *what* to compare.
3. **Every finding is grounded.** Each quote is re-found in the stored page or cell text. If it cannot be re-verified, the finding is dropped.

---

## How it works

```mermaid
flowchart LR
    A["Documents<br/>PDF · XLSX · PPTX · KMZ"] --> B["Ingest<br/>text, tables, OCR for scans"]
    B --> C[("SQLite store<br/>pages · tables · facts")]
    C --> D["Extract facts<br/>deterministic + optional AI"]
    D --> E["Validators<br/>plain-code checks"]
    R["Learned rules<br/>officer-approved"] --> E
    E --> F{"Grounding gate<br/>quote re-verified?"}
    F -- no --> X["Dropped and logged"]
    F -- yes --> G["Severity policy<br/>Critical · Major · Minor · Advisory"]
    G --> H["Findings<br/>FOR OFFICER REVIEW"]
    H --> I["Next.js UI<br/>XLSX · HTML · PDF export"]
```

### Learned rules, with the officer in the loop

```mermaid
flowchart TD
    P["Normative pages<br/>schedules, specifications"] --> A["Pass A: clause first"]
    P --> B["Pass B: parameter first<br/>reversed page order"]
    A --> M{"Parameter, value and<br/>operator agree?"}
    B --> M
    M -- yes --> S{"Value written in<br/>its own clause?"}
    M -- no --> U["Unverified"]
    S -- yes --> V["Verified"]
    S -- no --> U
    V --> O["Officer approves"]
    U --> O
    O --> AP["Approved rule<br/>reused on the next DPR"]
    V -. "until approved" .-> ADV["Findings capped at Advisory"]
    U -. "until approved" .-> ADV
```

---

## What it checks

| Family | Check ids | Example |
|---|---|---|
| Schedule continuity | `CONT-GAP`, `CONT-OVERLAP`, `CONT-LEN`, `CONT-TOTAL` | Row ends at 30+160, next row starts at 30+360 (200 m gap) |
| Chainage | `CH-EXTENT`, `CH-SYSTEMS`, `CH-BASE`, `CH-KML-STEP` | Project end 76+200 in one document, 76+500 in another |
| Identity | `ID-NH`, `ID-LENGTH`, `ID-SEGMENT` | A different highway's title on a slide |
| Arithmetic | `ARITH-QxR`, `ARITH-TOTAL`, `ARITH-SUM`, `ARITH-ERR` | Quantity x rate does not equal the amount; `#REF!` cells |
| Cross-document | `XDOC-COUNT`, `XDOC-VALUE` | "twelve minor bridges" in the report, 11 in Schedule A |
| Learned requirements | `REQ-CHECK`, `REQ-TABLE`, `REQ-STRETCH`, `REQ-CODE-REF` | Paved shoulder 1.5 m where the schedule says "not less than 2.5 m" |
| Outliers and hygiene | `OUT-COL`, `DUP-ITEM`, `COMP-EMPTY`, `COMP-NUMBERING` | A value 40x the column's typical value |

### What a finding looks like

| Field | Example (invented project NH-48B) |
|---|---|
| Check, severity | `ARITH-QxR`, Major |
| Title | BOQ amount calculation error |
| Expected / observed | 16,200,000 (9,000 x 1,800) / 17,200,000 |
| Evidence | Document, sheet and row, with the verbatim cells |
| Suggested action | Correct the amount or the rate and re-total |
| Banner | FOR OFFICER REVIEW |

Sample exports (XLSX, HTML, PDF) are in [`docs/sample_outputs/`](docs/sample_outputs/).

---

## Results

All numbers below are reproducible with the commands in [Evaluation](#evaluation). The caveats matter as much as the numbers.

### On the NHAI sample package (confidential, not published)

| Run | Critical | Major | Minor | Advisory |
|---|---|---|---|---|
| Latest full run | 2 | 26 | 68 | 19 |

Advisory dropped from 165 to 19 when generic rules were forced to match the right element (a rule about "service road width" no longer fires on a median row).
Seeded-error regression test (12 injected errors, deterministic path, re-run 14 Dec 2026): precision 1.00 (0 false positives), recall 0.67 (8 of 12).
The four misses are length edits that the injector places badly, not detector failures.

### Generalisation: four invented projects with planted errors

| Project | First-run score (AI on) | Latest score (AI on) | Deterministic only, re-run 14 Dec | Note |
|---|---|---|---|---|
| NH-927 | 10/12 | 12/12 | 9/12 | the tool was tuned on this one |
| NH-611 | 6/9 | 9/9 | 5/9 | misses fixed after the first run |
| NH-731 | 7/10 | 10/10 | 6/10 | misses fixed after the first run |
| NH-48B | **8/8** | 8/8 | 4/8 | written after the fixes, never tuned on |

The "AI on" columns were recorded in earlier runs with Gemini; they could not be reproduced on 14 Dec because the free-tier quota was exhausted
(HTTP 429). The deterministic column was re-run from scratch that day: 24 of 39 planted errors (62%). The AI stages add the prose counts,
column-name mapping and curve-versus-rule checks, which are exactly the misses in the deterministic column.

**Read this honestly:** on a project it had never seen, the tool found roughly two thirds to three quarters of the planted errors
before fixes, and each new project exposed a few wording-dependent misses. Full detail, including what was fixed and what was not, is in
[`docs/generalisation_test.md`](docs/generalisation_test.md).

---

## Quick start

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env                       # optional: LLM keys, not needed for --no-llm
brew install tesseract                     # optional: OCR for scanned pages
```

```bash
.venv/bin/python -m dpr.pipeline --data data --no-llm      # deterministic run: about 1 minute on documents already ingested; the first ingest of the NHAI sample takes tens of minutes (OCR and table model on scanned pages)
.venv/bin/python -m dpr.pipeline --data data               # adds AI facts, rule learning (needs keys)
.venv/bin/python -m dpr.api                                # JSON API on 127.0.0.1:8787
(cd web && npm install && npm run dev)                     # UI on http://localhost:3000
```

Data goes in `data/<Category>/<Category>/<files>`; code PDFs may be dropped in `data/_codes/`.
Try it without the confidential package: `python -m dpr.eval.synth4`, then `python -m dpr.pipeline --data data_synth4 --no-llm`.

### Optional AI layers (the tool runs without any of them)

```bash
.venv/bin/pip install -r requirements-optional.txt
```

| Layer | What it adds | Switch |
|---|---|---|
| [LangExtract](https://github.com/google/langextract) | Structure counts and project start, end and length read from sentences, each with its exact quote | on when installed and a Gemini key exists |
| [DSPy](https://dspy.ai) | Maps table column names to rule parameters, so "R (m)" is understood as radius | on when installed |
| [Docling](https://github.com/docling-project/docling) | Table reader for scanned pages and borderless tables | automatic for scanned pages; `DPR_DOCLING=1` for all pages |

### LLM providers (tried in this order)

| Setting | Model | Note |
|---|---|---|
| `GEMINI_API_KEY` | `gemini-2.5-flash` | primary |
| `GEMINI_API_KEY_2` | `gemini-3.5-flash-lite` | used when key 1 is exhausted |
| `GROQ_API_KEY` | `openai/gpt-oss-120b` | free tier is capped at 8k tokens a minute |
| `OLLAMA_MODEL` | e.g. `gemma4:e4b` | local fallback, no cloud key; slower and weaker (7/10 on NH-731) |

Answers are cached on disk, so reruns with unchanged prompts are fast. A daily quota error switches provider immediately.

---

## Evaluation

```bash
.venv/bin/python -m pytest tests/unit -q                   # 30 unit tests, run in under a second
.venv/bin/python -m dpr.eval.run                           # seeded-error evaluation (add --llm for the LLM run)
.venv/bin/python -m dpr.eval.synth4 && .venv/bin/python -m dpr.pipeline --data data_synth4 --db out/synth4.sqlite
.venv/bin/python -m dpr.eval.synth4 --score                # score against the planted ground truth
```

The same pattern works for `synth`, `synth2` and `synth3`.

## Repository layout

```
dpr/
  ingest/      PDF, XLSX, PPTX, KMZ readers, OCR, table extraction (+ Docling)
  extract/     deterministic facts, range tables, AI facts (LangExtract)
  rules/       two-pass requirement learning, rule store
  validate/    one module per check family: check_x(store) -> [issues]
  findings/    grounding gate, severity policy, wording
  llm/         provider client, cache, rate limits, JSON guard
  export/      XLSX, HTML, PDF
  eval/        error injector, scoring, synthetic projects
web/           Next.js review UI (Overview, Findings, Evidence, Rules, Export)
dpr/api.py     local JSON API the UI talks to (stdlib only)
config/        constants, severity policy
docs/          concept note, technical docs, accuracy, generalisation test, sample outputs
tests/         unit and integration tests
```

## Documentation

| Document | Contents |
|---|---|
| [`docs/concept_note.md`](docs/concept_note.md) | Solution, method, intended use |
| [`docs/technical.md`](docs/technical.md) | Architecture, validators, controls, limits |
| [`docs/accuracy_summary.md`](docs/accuracy_summary.md) | Seeded-error results |
| [`docs/generalisation_test.md`](docs/generalisation_test.md) | Four invented projects, what failed and what was fixed |
| [`docs/demo_script.md`](docs/demo_script.md) | Six-minute demo |
| [`docs/SUBMISSION.md`](docs/SUBMISSION.md) | Hackathon checklist |

## Limitations

- Drawings are read through their text layer only; there is no geometry.
- OCR text is noisy, so findings that rest only on OCR are capped at Advisory.
- Rule-versus-table checks depend on the AI reading the rule correctly; unconfirmed rules never go above Advisory.
- New wording can still cause misses: expect to review the findings and to add cases as projects arrive.
- Free-tier AI quotas apply; the deterministic checks need no network.

## Roadmap

Vector parsing of drawings, a versioned IRC code library, a chainage-equation solver, a multi-officer audit trail, PMIS integration, an on-premises model.

## Data confidentiality

The NHAI sample package is confidential and is **not** in this repository. `data/`, `source/`, `out/`, `.cache/` and `.env` are git-ignored.
Everything under `data_synth*/` is invented.
