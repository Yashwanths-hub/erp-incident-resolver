"use client";

import { useEffect, useState } from "react";
import { getEvalResults, runEval } from "@/lib/api";
import type { EvalRunSummary } from "@/lib/types";

export default function EvalPage() {
  const [summary, setSummary] = useState<EvalRunSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getEvalResults()
      .then((res) => setSummary(res))
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load eval results"))
      .finally(() => setLoading(false));
  }, []);

  async function handleRun() {
    setRunning(true);
    setError(null);
    try {
      const res = await runEval();
      setSummary(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Eval failed");
    } finally {
      setRunning(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">25-Ticket Evaluation Benchmark</h1>
          <p className="text-sm text-slate-600 mt-1">
            5 scenarios × 4 phrasing variations + 5 ambiguous/out-of-scope escalation cases.
          </p>
        </div>
        <button
          onClick={() => void handleRun()}
          disabled={running}
          className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
        >
          {running ? "Running 25-Ticket Eval..." : "Run 25-Ticket Eval"}
        </button>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">{error}</div>
      )}

      {loading ? (
        <div className="p-8 text-center text-sm text-slate-500">Loading latest eval results...</div>
      ) : !summary ? (
        <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-600">
          No evaluation run recorded yet. Click <strong>Run 25-Ticket Eval</strong> to execute the benchmark.
        </div>
      ) : (
        <>
          <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <p className="text-xs text-slate-500 uppercase font-semibold">Passed</p>
              <p className="text-2xl font-bold text-slate-900 mt-1">
                {summary.passed_cases}/{summary.total_cases}
              </p>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <p className="text-xs text-slate-500 uppercase font-semibold">Root-Cause Acc</p>
              <p className="text-2xl font-bold text-emerald-600 mt-1">
                {(summary.root_cause_accuracy * 100).toFixed(1)}%
              </p>
              <p className="text-[11px] text-slate-400">Target: ≥ 80%</p>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <p className="text-xs text-slate-500 uppercase font-semibold">Escalation Acc</p>
              <p className="text-2xl font-bold text-blue-600 mt-1">
                {(summary.correct_escalation_rate * 100).toFixed(1)}%
              </p>
              <p className="text-[11px] text-slate-400">Target: 100%</p>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <p className="text-xs text-slate-500 uppercase font-semibold">Avg Tool Calls</p>
              <p className="text-2xl font-bold text-slate-900 mt-1">{summary.avg_tool_calls}</p>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <p className="text-xs text-slate-500 uppercase font-semibold">Avg Latency</p>
              <p className="text-2xl font-bold text-slate-900 mt-1">{summary.avg_latency_ms.toFixed(1)} ms</p>
            </div>
          </div>

          <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="bg-slate-50 text-left font-semibold uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-3 py-3">Case</th>
                  <th className="px-3 py-3">Title</th>
                  <th className="px-3 py-3">Category</th>
                  <th className="px-3 py-3">Proposed Action</th>
                  <th className="px-3 py-3">Escalated</th>
                  <th className="px-3 py-3">Tools</th>
                  <th className="px-3 py-3">Latency</th>
                  <th className="px-3 py-3">Result</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {summary.results.map((r) => (
                  <tr key={r.case_id} className="hover:bg-slate-50">
                    <td className="px-3 py-2.5 font-mono font-semibold text-slate-700">{r.case_id}</td>
                    <td className="px-3 py-2.5 text-slate-900">{r.title}</td>
                    <td className="px-3 py-2.5 text-slate-700">{r.actual_category || "—"}</td>
                    <td className="px-3 py-2.5 font-mono text-slate-700">{r.actual_action || "—"}</td>
                    <td className="px-3 py-2.5">{r.actual_escalated ? "Yes" : "No"}</td>
                    <td className="px-3 py-2.5 font-mono">{r.tool_calls}</td>
                    <td className="px-3 py-2.5 font-mono">{r.latency_ms.toFixed(1)} ms</td>
                    <td className="px-3 py-2.5">
                      <span
                        className={`inline-flex rounded-full px-2 py-0.5 font-semibold ${
                          r.passed ? "bg-emerald-50 text-emerald-700" : "bg-rose-50 text-rose-700"
                        }`}
                      >
                        {r.passed ? "PASS" : "FAIL"}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
