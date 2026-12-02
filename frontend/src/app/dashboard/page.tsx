"use client";

import { useEffect, useState } from "react";
import { getMetrics } from "@/lib/api";
import type { Metrics } from "@/lib/types";

export default function DashboardPage() {
  const [minutesPerTicket, setMinutesPerTicket] = useState(25);
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    getMetrics(minutesPerTicket)
      .then((data) => {
        if (active) {
          setMetrics(data);
          setError(null);
        }
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : "Failed to load metrics");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [minutesPerTicket]);

  const maxCat = Math.max(1, ...Object.values(metrics?.by_category || { _: 1 }));
  const maxStatus = Math.max(1, ...Object.values(metrics?.by_status || { _: 1 }));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">AMS Operations Dashboard</h1>
          <p className="text-sm text-slate-600 mt-1">
            Ticket volume, auto-diagnosis accuracy, consultant approval rate, and estimated hours saved.
          </p>
        </div>
        <div className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white px-4 py-2">
          <label className="text-xs font-medium text-slate-600">Minutes saved per L1/L2 ticket:</label>
          <input
            type="number"
            min={5}
            max={120}
            value={minutesPerTicket}
            onChange={(e) => setMinutesPerTicket(Math.max(1, Number(e.target.value) || 25))}
            className="w-16 rounded border border-slate-300 px-2 py-1 text-sm font-semibold text-center"
          />
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">{error}</div>
      )}

      {loading && !metrics ? (
        <div className="p-8 text-center text-sm text-slate-500">Loading metrics...</div>
      ) : (
        metrics && (
          <>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <p className="text-xs font-semibold uppercase text-slate-500">Total Tickets</p>
                <p className="text-3xl font-bold text-slate-900 mt-1">{metrics.total_tickets}</p>
              </div>
              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <p className="text-xs font-semibold uppercase text-slate-500">Auto-Diagnosis Rate</p>
                <p className="text-3xl font-bold text-blue-600 mt-1">
                  {(metrics.auto_diagnosis_rate * 100).toFixed(1)}%
                </p>
              </div>
              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <p className="text-xs font-semibold uppercase text-slate-500">Proposal Approval Rate</p>
                <p className="text-3xl font-bold text-emerald-600 mt-1">
                  {(metrics.approval_rate * 100).toFixed(1)}%
                </p>
              </div>
              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <p className="text-xs font-semibold uppercase text-slate-500">Consultant Hours Saved</p>
                <p className="text-3xl font-bold text-indigo-600 mt-1">{metrics.estimated_hours_saved} hrs</p>
                <p className="text-xs text-slate-500 mt-1">
                  Avg diagnosis: {metrics.avg_time_to_diagnosis_seconds.toFixed(2)}s
                </p>
              </div>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
                <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-500">
                  Tickets by Status
                </h2>
                {Object.keys(metrics.by_status).length === 0 ? (
                  <p className="text-sm text-slate-500">No tickets yet.</p>
                ) : (
                  <div className="space-y-3">
                    {Object.entries(metrics.by_status).map(([status, count]) => (
                      <div key={status} className="space-y-1">
                        <div className="flex justify-between text-xs font-medium text-slate-700">
                          <span>{status}</span>
                          <span>{count}</span>
                        </div>
                        <div className="h-2.5 w-full rounded-full bg-slate-100 overflow-hidden">
                          <div
                            className="h-full rounded-full bg-blue-600"
                            style={{ width: `${(count / maxStatus) * 100}%` }}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
                <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-500">
                  Tickets by Category
                </h2>
                {Object.keys(metrics.by_category).length === 0 ? (
                  <p className="text-sm text-slate-500">No tickets yet.</p>
                ) : (
                  <div className="space-y-3">
                    {Object.entries(metrics.by_category).map(([cat, count]) => (
                      <div key={cat} className="space-y-1">
                        <div className="flex justify-between text-xs font-medium text-slate-700">
                          <span>{cat}</span>
                          <span>{count}</span>
                        </div>
                        <div className="h-2.5 w-full rounded-full bg-slate-100 overflow-hidden">
                          <div
                            className="h-full rounded-full bg-emerald-600"
                            style={{ width: `${(count / maxCat) * 100}%` }}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm flex flex-wrap gap-6 text-sm">
              <div>
                <span className="text-slate-500">Escalation Rate: </span>
                <strong className="text-slate-900">{(metrics.escalation_rate * 100).toFixed(1)}%</strong>
              </div>
              <div>
                <span className="text-slate-500">Total Tokens: </span>
                <strong className="text-slate-900">
                  {metrics.total_tokens_in.toLocaleString()} in / {metrics.total_tokens_out.toLocaleString()} out
                </strong>
              </div>
              <div>
                <span className="text-slate-500">Estimated LLM Cost: </span>
                <strong className="text-slate-900">${metrics.estimated_total_cost_usd.toFixed(4)}</strong>
              </div>
            </div>
          </>
        )
      )}
    </div>
  );
}
