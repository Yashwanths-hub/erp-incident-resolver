import type {
  AuditRun,
  EvalRunSummary,
  Metrics,
  Proposal,
  TicketDetail,
  TicketSummary,
  TicketTimeline,
} from "./types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers || {}),
    },
    cache: "no-store",
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API error ${res.status}: ${text}`);
  }
  return res.json() as Promise<T>;
}

export function listTickets(filters?: { status?: string; category?: string }): Promise<TicketSummary[]> {
  const params = new URLSearchParams();
  if (filters?.status) params.set("status", filters.status);
  if (filters?.category) params.set("category", filters.category);
  const qs = params.toString();
  return apiFetch<TicketSummary[]>(`/tickets${qs ? `?${qs}` : ""}`);
}

export function createTicket(payload: {
  title: string;
  description: string;
  reporter: string;
  erp_document_id?: string | null;
}): Promise<TicketDetail> {
  return apiFetch<TicketDetail>("/tickets", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function getTicket(id: number | string): Promise<TicketDetail> {
  return apiFetch<TicketDetail>(`/tickets/${id}`);
}

export function getTicketTimeline(id: number | string): Promise<TicketTimeline> {
  return apiFetch<TicketTimeline>(`/tickets/${id}/timeline`);
}

export function approveProposal(
  proposalId: number,
  payload: {
    decided_by: string;
    edited_reply?: string;
    rating?: number;
    comment?: string;
  }
): Promise<Proposal> {
  return apiFetch<Proposal>(`/proposals/${proposalId}/approve`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function rejectProposal(
  proposalId: number,
  payload: {
    decided_by: string;
    reason: string;
    rating?: number;
  }
): Promise<Proposal> {
  return apiFetch<Proposal>(`/proposals/${proposalId}/reject`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function editProposal(
  proposalId: number,
  payload: {
    decided_by: string;
    edited_reply: string;
    comment?: string;
    rating?: number;
    params?: Record<string, unknown>;
    approve_after_edit?: boolean;
  }
): Promise<Proposal> {
  return apiFetch<Proposal>(`/proposals/${proposalId}/edit`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function getMetrics(minutesPerTicket = 25): Promise<Metrics> {
  return apiFetch<Metrics>(`/metrics?minutes_per_ticket=${minutesPerTicket}`);
}

export function runConfigAudit(): Promise<AuditRun> {
  return apiFetch<AuditRun>("/audit/run", { method: "POST" });
}

export function runEval(): Promise<EvalRunSummary> {
  return apiFetch<EvalRunSummary>("/eval/run", { method: "POST" });
}

export function getEvalResults(): Promise<EvalRunSummary | null> {
  return apiFetch<EvalRunSummary | null>("/eval/results");
}
