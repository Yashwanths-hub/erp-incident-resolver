export interface TicketSummary {
  id: number;
  title: string;
  description: string;
  reporter: string;
  erp_document_id: string | null;
  category: string | null;
  priority: string | null;
  status: string;
  confidence: number | null;
  trace_id: string;
  created_at: string;
  resolved_at: string | null;
}

export interface EvidenceItem {
  tool: string;
  summary: string;
  data?: Record<string, unknown>;
}

export interface AgentRun {
  id: number;
  ticket_id: number;
  stage: string;
  model: string;
  tokens_in: number;
  tokens_out: number;
  started_at: string;
  finished_at: string | null;
  outcome: string;
}

export interface Proposal {
  id: number;
  ticket_id: number;
  action_type: string;
  params: Record<string, unknown>;
  api_preview: {
    method: string;
    endpoint: string;
    payload: Record<string, unknown>;
  } | null;
  explanation: string;
  status: "pending" | "approved" | "rejected" | "executed" | "failed";
  decided_by: string | null;
  decided_at: string | null;
  reason: string | null;
  execution_result: Record<string, unknown> | null;
}

export interface Feedback {
  id: number;
  ticket_id: number;
  rating: number | null;
  edited_reply: string | null;
  comment: string | null;
  created_at: string;
}

export interface TicketDetail extends TicketSummary {
  entities: Record<string, string | null>;
  root_cause: string | null;
  evidence: EvidenceItem[];
  user_reply_draft: string | null;
  escalation_reason: string | null;
  runs: AgentRun[];
  proposals: Proposal[];
  feedbacks: Feedback[];
}

export interface TimelineStep {
  id: number;
  run_id: number;
  stage: string;
  model: string;
  type: "tool_call" | "tool_result" | "model_message";
  name: string;
  input: unknown;
  output: unknown;
  timestamp: string;
}

export interface TicketTimeline {
  ticket_id: number;
  trace_id: string;
  status: string;
  runs: AgentRun[];
  steps: TimelineStep[];
  proposals: Proposal[];
  feedbacks: Feedback[];
}

export interface Metrics {
  total_tickets: number;
  by_status: Record<string, number>;
  by_category: Record<string, number>;
  auto_diagnosis_rate: number;
  approval_rate: number;
  escalation_rate: number;
  avg_time_to_diagnosis_seconds: number;
  minutes_per_ticket_assumed: number;
  estimated_hours_saved: number;
  total_tokens_in: number;
  total_tokens_out: number;
  estimated_total_cost_usd: number;
}

export interface AuditFinding {
  rule_id: string;
  rule_name: string;
  severity: "high" | "medium" | "low";
  description: string;
  affected_records: Array<Record<string, unknown>>;
  recommendation: string;
}

export interface AuditRun {
  checked_at: string;
  total_findings: number;
  findings_by_severity: Record<string, number>;
  findings: AuditFinding[];
}

export interface EvalCaseResult {
  case_id: string;
  title: string;
  expected_category: string;
  actual_category: string | null;
  expected_action: string | null;
  actual_action: string | null;
  expected_escalated: boolean;
  actual_escalated: boolean;
  confidence: number | null;
  tool_calls: number;
  latency_ms: number;
  estimated_cost_usd: number;
  passed: boolean;
  failure_reason: string | null;
}

export interface EvalRunSummary {
  eval_run_id: string;
  total_cases: number;
  passed_cases: number;
  category_accuracy: number;
  root_cause_accuracy: number;
  correct_action_rate: number;
  correct_escalation_rate: number;
  avg_tool_calls: number;
  avg_latency_ms: number;
  avg_cost_usd: number;
  results: EvalCaseResult[];
}
