"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import {
  approveProposal,
  editProposal,
  getTicket,
  getTicketTimeline,
  rejectProposal,
} from "@/lib/api";
import type { Proposal, TicketDetail, TicketTimeline } from "@/lib/types";

function statusColor(status: string) {
  switch (status) {
    case "Resolved":
    case "executed":
      return "bg-emerald-50 text-emerald-700 border-emerald-200";
    case "Awaiting Approval":
    case "pending":
      return "bg-amber-50 text-amber-800 border-amber-200";
    case "Escalated":
    case "failed":
      return "bg-rose-50 text-rose-700 border-rose-200";
    case "Rejected":
    case "rejected":
      return "bg-slate-100 text-slate-700 border-slate-300";
    default:
      return "bg-blue-50 text-blue-700 border-blue-200";
  }
}

export default function TicketDetailPage() {
  const params = useParams();
  const ticketId = String(params.id);

  const [ticket, setTicket] = useState<TicketDetail | null>(null);
  const [timeline, setTimeline] = useState<TicketTimeline | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [consultantName, setConsultantName] = useState("Arjun (L1/L2 Consultant)");
  const [editedReply, setEditedReply] = useState("");
  const [paramsText, setParamsText] = useState("");
  const [rejectReason, setRejectReason] = useState("");
  const [rating, setRating] = useState<number>(5);
  const [actionBusy, setActionBusy] = useState(false);
  const [actionMessage, setActionMessage] = useState<string | null>(null);
  const [expandedSteps, setExpandedSteps] = useState<Record<number, boolean>>({});

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [t, tl] = await Promise.all([getTicket(ticketId), getTicketTimeline(ticketId)]);
      setTicket(t);
      setTimeline(tl);
      setEditedReply(t.user_reply_draft || "");
      const pending = t.proposals.find((p) => p.status === "pending") || t.proposals[0];
      if (pending) {
        setParamsText(JSON.stringify(pending.params, null, 2));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load ticket");
    } finally {
      setLoading(false);
    }
  }, [ticketId]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  async function handleApprove(proposal: Proposal) {
    setActionBusy(true);
    setActionMessage(null);
    try {
      await approveProposal(proposal.id, {
        decided_by: consultantName,
        edited_reply: editedReply !== ticket?.user_reply_draft ? editedReply : undefined,
        rating,
      });
      setActionMessage("Proposal approved and executed in ERPNext.");
      await loadData();
    } catch (err) {
      setActionMessage(err instanceof Error ? err.message : "Approval failed");
    } finally {
      setActionBusy(false);
    }
  }

  async function handleSaveEdit(proposal: Proposal, approveAfter: boolean) {
    setActionBusy(true);
    setActionMessage(null);
    try {
      let parsedParams: Record<string, unknown> | undefined = undefined;
      if (paramsText.trim()) {
        parsedParams = JSON.parse(paramsText);
      }
      await editProposal(proposal.id, {
        decided_by: consultantName,
        edited_reply: editedReply,
        params: parsedParams,
        rating,
        approve_after_edit: approveAfter,
      });
      setActionMessage(
        approveAfter
          ? "Edits saved, proposal approved, and ERPNext updated."
          : "Reply and parameter edits saved."
      );
      await loadData();
    } catch (err) {
      setActionMessage(err instanceof Error ? err.message : "Edit failed");
    } finally {
      setActionBusy(false);
    }
  }

  async function handleReject(proposal: Proposal) {
    if (!rejectReason.trim()) {
      setActionMessage("Please enter a rejection reason before rejecting.");
      return;
    }
    setActionBusy(true);
    setActionMessage(null);
    try {
      await rejectProposal(proposal.id, {
        decided_by: consultantName,
        reason: rejectReason.trim(),
        rating,
      });
      setActionMessage("Proposal rejected and feedback stored.");
      await loadData();
    } catch (err) {
      setActionMessage(err instanceof Error ? err.message : "Reject failed");
    } finally {
      setActionBusy(false);
    }
  }

  if (loading) {
    return <div className="p-10 text-center text-sm text-slate-500">Loading ticket #{ticketId}...</div>;
  }

  if (error || !ticket) {
    return (
      <div className="rounded-xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-700">
        {error || "Ticket not found"}
      </div>
    );
  }

  const activeProposal = ticket.proposals[0] || null;
  const totalTokensIn = ticket.runs.reduce((acc, r) => acc + (r.tokens_in || 0), 0);
  const totalTokensOut = ticket.runs.reduce((acc, r) => acc + (r.tokens_out || 0), 0);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 text-xs text-slate-500 mb-1">
            <Link href="/" className="hover:underline">
              Tickets
            </Link>
            <span>/</span>
            <span className="font-mono">#{ticket.id}</span>
            <span>•</span>
            <span className="font-mono">Trace: {ticket.trace_id}</span>
          </div>
          <h1 className="text-2xl font-bold text-slate-900">{ticket.title}</h1>
        </div>
        <div className="flex items-center gap-2">
          <span className="rounded-md bg-slate-100 px-2.5 py-1 text-xs font-semibold text-slate-700">
            {ticket.category || "Uncategorized"}
          </span>
          <span className="rounded-md bg-slate-100 px-2.5 py-1 text-xs font-semibold text-slate-700">
            {ticket.priority || "P3"}
          </span>
          <span className={`rounded-full border px-3 py-1 text-xs font-semibold ${statusColor(ticket.status)}`}>
            {ticket.status}
          </span>
        </div>
      </div>

      {/* Left: Ticket, Root Cause, Evidence, Draft Reply | Right: Investigation Timeline */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-6 space-y-5">
          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-500">
                Ticket & Triage
              </h2>
              <span className="text-xs font-mono text-slate-500">
                Confidence:{" "}
                <strong className="text-slate-800">
                  {ticket.confidence !== null ? `${Math.round(ticket.confidence * 100)}%` : "—"}
                </strong>
              </span>
            </div>
            <p className="text-sm text-slate-800 whitespace-pre-wrap">{ticket.description}</p>
            <div className="grid grid-cols-2 gap-2 pt-2 border-t border-slate-100 text-xs text-slate-600">
              <div>
                Reporter: <strong className="text-slate-900">{ticket.reporter}</strong>
              </div>
              <div>
                Doc ID: <strong className="text-slate-900">{ticket.erp_document_id || "—"}</strong>
              </div>
            </div>
            {Object.values(ticket.entities || {}).some(Boolean) && (
              <div className="pt-2 border-t border-slate-100">
                <p className="text-xs font-medium text-slate-500 mb-1.5">Extracted Entities</p>
                <div className="flex flex-wrap gap-1.5">
                  {Object.entries(ticket.entities).map(
                    ([k, v]) =>
                      v && (
                        <span
                          key={k}
                          className="rounded bg-slate-100 px-2 py-0.5 text-xs font-mono text-slate-700"
                        >
                          {k}: {v}
                        </span>
                      )
                  )}
                </div>
              </div>
            )}
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
            <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-500">
              Root Cause & Evidence
            </h2>
            {ticket.escalation_reason && (
              <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
                <strong>Escalation Reason:</strong> {ticket.escalation_reason}
              </div>
            )}
            <p className="text-sm text-slate-900 font-medium">{ticket.root_cause || "Pending investigation"}</p>
            {ticket.evidence.length > 0 && (
              <ul className="space-y-2 pt-1">
                {ticket.evidence.map((ev, idx) => (
                  <li key={idx} className="rounded-lg border border-slate-200 bg-slate-50 p-2.5 text-xs">
                    <span className="inline-block rounded bg-blue-100 text-blue-800 font-mono px-1.5 py-0.5 mr-2">
                      {ev.tool}
                    </span>
                    <span className="text-slate-700">{ev.summary}</span>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
            <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-500">
              Draft User Reply
            </h2>
            <textarea
              rows={4}
              value={editedReply}
              onChange={(e) => setEditedReply(e.target.value)}
              className="w-full rounded-lg border border-slate-300 p-3 text-sm text-slate-800 focus:border-blue-500 focus:outline-none"
            />
          </section>
        </div>

        {/* Right Side: Audit Timeline */}
        <div className="lg:col-span-6">
          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-500">
                Investigation & Audit Timeline
              </h2>
              <span className="text-xs font-mono text-slate-500">
                Tokens: {totalTokensIn} in / {totalTokensOut} out
              </span>
            </div>

            <div className="space-y-3 max-h-[560px] overflow-y-auto pr-1">
              {(timeline?.steps || []).map((step) => {
                const isOpen = !!expandedSteps[step.id];
                return (
                  <div key={step.id} className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span
                          className={`rounded px-1.5 py-0.5 font-mono font-semibold ${
                            step.type === "tool_call"
                              ? "bg-indigo-100 text-indigo-800"
                              : step.type === "tool_result"
                              ? "bg-emerald-100 text-emerald-800"
                              : "bg-slate-200 text-slate-800"
                          }`}
                        >
                          {step.type}
                        </span>
                        <span className="font-mono font-semibold text-slate-900">{step.name}</span>
                        <span className="text-slate-400">({step.stage})</span>
                      </div>
                      <button
                        type="button"
                        onClick={() =>
                          setExpandedSteps((prev) => ({ ...prev, [step.id]: !prev[step.id] }))
                        }
                        className="text-blue-600 hover:underline font-medium"
                      >
                        {isOpen ? "Hide JSON" : "Inspect"}
                      </button>
                    </div>
                    {isOpen && (
                      <div className="mt-2 space-y-2 border-t border-slate-200 pt-2">
                        {step.input !== null && step.input !== undefined && (
                          <div>
                            <p className="text-[11px] font-semibold text-slate-500 mb-1">Input</p>
                            <pre className="overflow-x-auto rounded bg-slate-900 text-slate-100 p-2 text-[11px]">
                              {JSON.stringify(step.input, null, 2)}
                            </pre>
                          </div>
                        )}
                        {step.output !== null && step.output !== undefined && (
                          <div>
                            <p className="text-[11px] font-semibold text-slate-500 mb-1">Output</p>
                            <pre className="overflow-x-auto rounded bg-slate-900 text-slate-100 p-2 text-[11px]">
                              {JSON.stringify(step.output, null, 2)}
                            </pre>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </section>
        </div>
      </div>

      {/* Bottom: Human-in-the-Loop Proposal Card */}
      {activeProposal && (
        <section className="rounded-xl border-2 border-blue-200 bg-white p-6 shadow-sm space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-bold text-slate-900">
                Proposed ERP Write Action (Human Approval Required)
              </h2>
              <p className="text-xs text-slate-600 mt-0.5">{activeProposal.explanation}</p>
            </div>
            <span
              className={`rounded-full border px-3 py-1 text-xs font-semibold ${statusColor(
                activeProposal.status
              )}`}
            >
              {activeProposal.status}
            </span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-1">
                Action Type & Parameters
              </p>
              <div className="text-xs font-mono bg-slate-100 rounded px-2.5 py-1.5 mb-2 text-slate-800">
                action_type: <strong>{activeProposal.action_type}</strong>
              </div>
              {activeProposal.status === "pending" ? (
                <textarea
                  rows={5}
                  value={paramsText}
                  onChange={(e) => setParamsText(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 p-2.5 font-mono text-xs bg-slate-50"
                />
              ) : (
                <pre className="rounded-lg bg-slate-900 text-slate-100 p-3 text-xs overflow-x-auto">
                  {JSON.stringify(activeProposal.params, null, 2)}
                </pre>
              )}
            </div>

            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-1">
                Exact ERPNext API Call Preview
              </p>
              <pre className="rounded-lg bg-slate-900 text-emerald-300 p-3 text-xs overflow-x-auto">
                {JSON.stringify(activeProposal.api_preview, null, 2)}
              </pre>
              {activeProposal.execution_result && (
                <div className="mt-3">
                  <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-1">
                    ERP Execution Result
                  </p>
                  <pre className="rounded-lg bg-emerald-950 text-emerald-100 p-3 text-xs overflow-x-auto">
                    {JSON.stringify(activeProposal.execution_result, null, 2)}
                  </pre>
                </div>
              )}
            </div>
          </div>

          {actionMessage && (
            <div className="rounded-lg border border-blue-200 bg-blue-50 p-3 text-xs text-blue-800">
              {actionMessage}
            </div>
          )}

          {activeProposal.status === "pending" ? (
            <div className="border-t border-slate-200 pt-4 space-y-3">
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Reviewer</label>
                  <input
                    value={consultantName}
                    onChange={(e) => setConsultantName(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">
                    Diagnosis Quality (1-5)
                  </label>
                  <select
                    value={rating}
                    onChange={(e) => setRating(Number(e.target.value))}
                    className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                  >
                    {[5, 4, 3, 2, 1].map((n) => (
                      <option key={n} value={n}>
                        {n} / 5
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">
                    Rejection Reason (if rejecting)
                  </label>
                  <input
                    value={rejectReason}
                    onChange={(e) => setRejectReason(e.target.value)}
                    placeholder="e.g., Closing policy forbids unfreezing"
                    className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                  />
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-3 pt-1">
                <button
                  disabled={actionBusy}
                  onClick={() => void handleApprove(activeProposal)}
                  className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
                >
                  Approve & Execute Write
                </button>
                <button
                  disabled={actionBusy}
                  onClick={() => void handleSaveEdit(activeProposal, true)}
                  className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
                >
                  Save Edits & Approve
                </button>
                <button
                  disabled={actionBusy}
                  onClick={() => void handleSaveEdit(activeProposal, false)}
                  className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                >
                  Save Reply/Param Edits Only
                </button>
                <button
                  disabled={actionBusy}
                  onClick={() => void handleReject(activeProposal)}
                  className="rounded-lg bg-rose-600 px-4 py-2 text-sm font-semibold text-white hover:bg-rose-700 disabled:opacity-50 ml-auto"
                >
                  Reject Proposal
                </button>
              </div>
            </div>
          ) : (
            <div className="border-t border-slate-200 pt-3 text-xs text-slate-600">
              Decided by <strong>{activeProposal.decided_by}</strong>
              {activeProposal.reason ? ` — Reason: ${activeProposal.reason}` : ""}
            </div>
          )}
        </section>
      )}
    </div>
  );
}
