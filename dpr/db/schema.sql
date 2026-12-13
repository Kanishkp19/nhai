CREATE TABLE IF NOT EXISTS documents(doc_id TEXT PRIMARY KEY, path TEXT, name TEXT, doc_type TEXT,
  category TEXT, size_bytes INTEGER, n_pages INTEGER, title TEXT, ingested_at TEXT);
CREATE TABLE IF NOT EXISTS pages(doc_id TEXT REFERENCES documents, page_no INTEGER, sheet TEXT,
  text TEXT, source TEXT, char_count INTEGER, has_images INTEGER, project_tag TEXT,
  PRIMARY KEY(doc_id, page_no));
CREATE VIRTUAL TABLE IF NOT EXISTS pages_fts USING fts5(text, doc_id UNINDEXED, page_no UNINDEXED);
CREATE TABLE IF NOT EXISTS tables_(table_id TEXT PRIMARY KEY, doc_id TEXT, page_no INTEGER, sheet TEXT,
  caption TEXT, header_json TEXT, rows_json TEXT, cell_refs_json TEXT, bbox_json TEXT);
CREATE TABLE IF NOT EXISTS facts(fact_id TEXT PRIMARY KEY, doc_id TEXT, page_no INTEGER, sheet TEXT,
  cell_ref TEXT, table_id TEXT, row_idx INTEGER, subject TEXT, attribute TEXT, value_raw TEXT,
  value_num REAL, unit TEXT, ch_from_m REAL, ch_to_m REAL, ch_system TEXT, quote TEXT,
  extractor TEXT, confidence REAL, canonical_key TEXT, project_tag TEXT);
CREATE INDEX IF NOT EXISTS ix_facts_key ON facts(canonical_key);
CREATE TABLE IF NOT EXISTS entity_aliases(alias TEXT PRIMARY KEY, canonical_key TEXT,
  source TEXT CHECK(source IN ('rule','llm','officer')), approved INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS requirements(req_id TEXT PRIMARY KEY, clause_hash TEXT, source_doc_id TEXT,
  page_no INTEGER, clause_ref TEXT, clause_text TEXT, code_name TEXT, subject TEXT, parameter TEXT,
  canonical_key TEXT, operator TEXT, value TEXT, value_max REAL, unit TEXT, conditions_json TEXT,
  ch_from_m REAL, ch_to_m REAL, status TEXT, pass_a_json TEXT, pass_b_json TEXT, scope TEXT,
  reviewed_by TEXT, reviewed_at TEXT, note TEXT);
CREATE INDEX IF NOT EXISTS ix_req_hash ON requirements(clause_hash);
CREATE TABLE IF NOT EXISTS runs(run_id TEXT PRIMARY KEY, started_at TEXT, finished_at TEXT,
  data_root TEXT, llm_calls INTEGER, cache_hits INTEGER, status TEXT, notes TEXT);
CREATE TABLE IF NOT EXISTS findings(finding_id TEXT PRIMARY KEY, run_id TEXT REFERENCES runs,
  check_id TEXT, category TEXT, severity TEXT, title TEXT, description TEXT, suggested_action TEXT,
  expected TEXT, observed TEXT, delta TEXT, requirement_id TEXT, wording_source TEXT,
  status TEXT DEFAULT 'open', officer_note TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS finding_evidence(finding_id TEXT REFERENCES findings, seq INTEGER,
  doc_id TEXT, page_no INTEGER, sheet TEXT, cell_ref TEXT, table_ref TEXT, chapter TEXT,
  quote TEXT, value TEXT, quote_verified INTEGER, PRIMARY KEY(finding_id, seq));
CREATE TABLE IF NOT EXISTS alignment_points(doc_id TEXT, chainage_m REAL, raw TEXT, lon REAL, lat REAL);
