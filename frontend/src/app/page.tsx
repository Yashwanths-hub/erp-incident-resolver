"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { listTickets } from "@/lib/api";
import type { TicketSummary } from "@/lib/types";

const STATUSES = ["", "New", "Investigating", "Awaiting Approval", "Resolved", "Escalated", "Rejected"];
const CATEGORIES = [
  "",
  "Finance/Accounting",
  "Stock/Inventory",
  "Sales",
  "Purchasing",
  "Access/Permissions",
  "Master Data",
  "Other",
];

function statusBadge(status: string) {
  switch (status) {
    case "Resolved":
      return "bg-emerald-50 text-emerald-700 border-emerald-200";
    case "Awaiting Approval":
      return "bg-amber-50 text-amber-800 border-amber-200";
    case "Escalated":
      return "bg-rose-50 text-rose-700 border-rose-200";
    case "Rejected":
      return "bg-slate-100 text-slate-700 border-slate-300";
    default:
      return "bg-blue-50 text-blue-700 border-blue-200";
  }
}

export default function TicketListPage() {
  const [tickets, setTickets] = useState<TicketSummary[]>([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const data = await listTickets({
        status: statusFilter || undefined,
        category: categoryFilter || undefined,
      });
      setTickets(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load tickets");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load();
  }, [statusFilter, categoryFilter]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">ERP Support Tickets</h1>
          <p className="text-sm text-slate-600 mt-1">
            Automated triage, read-only ERPNext investigation, and human-in-the-loop approvals.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={() => void load()}
            className="rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            Refresh
          </button>
          <Link
            href="/tickets/new"
            className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
          >
            New Ticket
          </Link>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-4 rounded-xl border border-slate-200 bg-white p-4">
        <div>
          <label className="block text-xs font-medium text-slate-500 mb-1">Status</label>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm text-slate-800"
          >
            {STATUSES.map((s) => (
              <option key={s || "all"} value={s}>
                {s || "All Statuses"}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-500 mb-1">Category</label>
          <select
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm text-slate-800"
          >
            {CATEGORIES.map((c) => (
              <option key={c || "all"} value={c}>
                {c || "All Categories"}
              </option>
            ))}
          </select>
        </div>
        <div className="ml-auto text-sm text-slate-500">
          Showing <span className="font-semibold text-slate-800">{tickets.length}</span> ticket(s)
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
          {error}
        </div>
      )}

      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
        {loading ? (
          <div className="p-8 text-center text-sm text-slate-500">Loading tickets...</div>
        ) : tickets.length === 0 ? (
          <div className="p-10 text-center space-y-3">
            <p className="text-slate-600 text-sm">No tickets match the current filters.</p>
            <Link
              href="/tickets/new"
              className="inline-block rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
            >
              Submit First Incident Ticket
            </Link>
          </div>
        ) : (
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wider text-slate-500">
              <tr>
                <th className="px-4 py-3">ID</th>
                <th className="px-4 py-3">Ticket</th>
                <th className="px-4 py-3">Category</th>
                <th className="px-4 py-3">Priority</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Confidence</th>
                <th className="px-4 py-3">Reporter</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {tickets.map((t) => (
                <tr key={t.id} className="hover:bg-slate-50 transition">
                  <td className="px-4 py-3 font-mono text-xs text-slate-500">#{t.id}</td>
                  <td className="px-4 py-3">
                    <Link href={`/tickets/${t.id}`} className="font-medium text-blue-700 hover:underline">
                      {t.title}
                    </Link>
                    <p className="text-xs text-slate-500 line-clamp-1 mt-0.5">{t.description}</p>
                  </td>
                  <td className="px-4 py-3 text-slate-700">{t.category || "—"}</td>
                  <td className="px-4 py-3">
                    <span className="inline-flex rounded bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-700">
                      {t.priority || "—"}
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    <span
                      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${statusBadge(
                        t.status
                      )}`}
                    >
                      {t.status}
                    </span>
                  </td>
                  <td className="px-4 py-3 font-mono text-xs text-slate-700">
                    {t.confidence !== null ? `${Math.round(t.confidence * 100)}%` : "—"}
                  </td>
                  <td className="px-4 py-3 text-slate-600">{t.reporter}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
