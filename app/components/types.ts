export type Evidence = {
  id: string;
  tool: string;
  request: Record<string, unknown>;
  summary: Record<string, any>;
  source_url: string;
  as_of: string | null;
  evidence_date: string | null;
  response_sha256: string;
  fetched_at: string;
  cached: boolean;
  prev_hash: string;
  hash: string;
};

export type CheckItem = { answer: string; finding: string; evidence_ids: string[] };

export type Validator = {
  checklist: Record<string, CheckItem>;
  labelled_status: string;
  case_quality: string;
  responses_to_objections: { objection_code: string; response: string; concede: boolean; evidence_ids: string[] }[];
  proposed_verdict: string;
  reason_code: string;
  confidence: string;
  rationale: string;
};

export type Objection = { code: string; claim: string; severity: string; evidence_ids: string[] };

export type Report = {
  title: string;
  summary: { text: string; evidence_ids: string[] };
  sections: { heading: string; paragraphs: { text: string; evidence_ids: string[] }[] }[];
  key_numbers: { label: string; value: string; evidence_id: string }[];
  recommended_action: string;
  limitations: string[];
};

export type Candidate = {
  pts: string[];
  evidence_id: string;
  stats: Record<string, any>;
  focus: boolean;
  dme: boolean;
  validator_1?: Validator;
  skeptic?: { objections: Objection[]; overall: string; dropped_without_evidence?: Objection[] };
  validator_final?: Validator;
  verdict?: { final_verdict: string; reason_code: string; overrides: string[] };
  report?: Report;
  grounding?: { passed: boolean; failures: string[]; claims_checked: number; ledger_chain_valid: boolean };
};

export type Run = {
  id: string;
  label: string | null;
  drugs: string[];
  as_of: string;
  status: string;
  step: number;
  blinded: boolean;
  candidates: Candidate[];
  cursor: { candidate: number; phase: string };
  events: { t: string; type: string; [k: string]: any }[];
  ledger: Evidence[];
  usage: { input_tokens: number; output_tokens: number; cache_read_tokens: number; cost_usd: number; agent_seconds: number };
  decision: { reviewer: string; decision: string; note: string; at: string; ledger_head: string } | null;
  error: string | null;
  busy?: boolean;
  replay_of?: string;
  created_at?: string;
};

export type Sample = {
  id: string;
  title: string;
  subtitle: string;
  drugs: string[];
  as_of: string;
  focus_pts: string[][];
};

// Revealed only after a human decision: GET /api/samples/{id}/outcome?run_id=...
export type Outcome = { truth: "positive" | "negative" | string; summary: string; date: string; source: string };
