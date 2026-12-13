export type Severity = "Critical" | "Major" | "Minor" | "Advisory";
export type FindingStatus = "open" | "accepted" | "dismissed";
export type RuleStatus = "verified" | "unverified" | "approved" | "rejected";

export const SEVERITIES: Severity[] = ["Critical", "Major", "Minor", "Advisory"];

export interface Evidence {
  doc_id: string;
  doc_name: string;
  page_no: number;
  sheet: string | null;
  cell_ref: string | null;
  table_ref: string | null;
  chapter: string | null;
  quote: string;
  value: string | null;
  quote_verified: boolean;
}

export interface Rule {
  req_id: string;
  source_doc_id: string;
  page_no: number;
  clause_ref: string | null;
  clause_text: string;
  code_name: string | null;
  subject: string;
  parameter: string;
  operator: string;
  value: number | string | null;
  unit: string | null;
  status: RuleStatus;
  pass_a: Record<string, unknown>;
  pass_b: Record<string, unknown> | null;
  note: string | null;
}

export interface Finding {
  finding_id: string;
  check_id: string;
  category: string;
  severity: Severity;
  title: string;
  description: string;
  suggested_action: string;
  evidence: Evidence[];
  requirement: Rule | null;
  expected: string | null;
  observed: string | null;
  delta: string | null;
  wording_source: "llm" | "template";
  status: FindingStatus;
  officer_note: string | null;
}

export interface Summary {
  run_id: string | null;
  run: { started_at: string; finished_at: string | null; llm_calls: number; cache_hits: number; data_root: string } | null;
  total: number;
  severity: Record<Severity, number>;
  status: Partial<Record<FindingStatus, number>>;
  categories: Record<string, number>;
  checks: Record<string, number>;
  documents: { doc_id: string; name: string; category: string; type: string; pages: number }[];
  stats: { dropped_ungrounded?: number; seconds?: number } & Record<string, unknown>;
  requirements: Partial<Record<RuleStatus, number>>;
}

export interface RuleGroup {
  ids: string[];
  count: number;
  document: string;
  rule: Rule;
}

export interface EvidencePage {
  doc_id: string;
  doc_name: string;
  page_no: number;
  sheet: string | null;
  text: string;
  doc_type: string;
  n_pages: number;
}

export interface RunState {
  state: "idle" | "running" | "done" | "error";
  message: string;
}
