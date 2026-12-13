# Concept note: DPR Review Assistant

**Problem.** A DPR is ~10 documents and 700+ pages. Reviewers cross-check chainages, lengths, counts, estimates and code clauses by hand; inconsistencies slip through.

**Solution.** The assistant ingests the whole package, extracts facts with their source quotes, and runs generic validators. Output is a list of observations,
each with severity, suggested action and 1+ verbatim evidence quotes linked to document/page/cell, all tagged FOR OFFICER REVIEW.

**Three principles.** (1) Learned, not hard-coded, requirements: an LLM reads clauses twice (two independent passes); an officer approves; approved rules are reused.
(2) Maths is code: sums, qty x rate, interval gaps, comparisons are Python. (3) Grounded evidence: a finding without a re-verifiable quote is dropped.

**Workflow.** ingest -> facts -> (rules) -> validators -> observations -> officer accepts/dismisses; decisions feed the rule library.

**Sample result.** On the NHAI sample package the tool detects: two chainage systems used without an equation, a foreign project title on a presentation slide (Critical), project end-chainage and length figures that disagree across documents, an implausible service-road width in a schedule table, `#REF!/#N/A` cells in the estimate, and a clean TCS schedule (a true negative). Details of the confidential package are not published here.

**Feasibility and scalability.** Free stack (Python, SQLite, Streamlit; Gemini/Groq free tiers with cache), runs on a laptop, deterministic mode needs no network.
Any DPR layout works without code changes; the rule library grows with approvals; SQLite can move to Postgres.

**Limitations / roadmap.** See `docs/technical.md`.
