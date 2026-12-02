"use client";

import { useState } from "react";
import { runConfigAudit } from "@/lib/api";
import type { AuditRun } from "@/lib/types";

function sevStyle(sev: string) {
  if (sev === "high") return "bg-rose-50 text-rose-700 border-rose-200";
  if (sev === "medium") return "bg-amber-50 text-amber-800 border-amber-200";
  return "bg-slate-100 text-slate-700 border-slate-200";
}

export default function ConfigAuditPage() {
  const [audit, setAudit] = useState<AuditRun | null>(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleRun() {
    setRunning(true);
    setError(null);
    try {
      const res = await runConfigAudit();
      setAudit(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Config audit failed");
    } finally {
      setRunning(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">ERPNext Config Auditor</h1>
          <p className="text-sm text-slate-600 mt-1">
            One-click scan for risky or inconsistent ERPNext settings (credit limits, valuation rates, stale roles, negative stock).
          </p>
        </div>
        <button
          onClick={() => void handleRun()}
          disabled={running}
          className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
        >
          {running ? "Scanning ERPNext..." : "Run Config Scan"}
        </button>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">{error}</div>
      )}

      {!audit ? (
        <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-600">
          Click <strong>Run Config Scan</strong> to inspect live ERPNext configuration against all 6 audit rules.
        </div>
      ) : (
        <div className="space-y-4">
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <p className="text-xs text-slate-500 uppercase font-semibold">Total Findings</p>
              <p className="text-2xl font-bold text-slate-900 mt-1">{audit.total_findings}</p>
            </div>
            <div className="rounded-xl border border-rose-200 bg-rose-50 p-4">
              <p className="text-xs text-rose-700 uppercase font-semibold">High Severity</p>
              <p className="text-2xl font-bold text-rose-700 mt-1">{audit.findings_by_severity.high || 0}</p>
            </div>
            <div className="rounded-xl border border-amber-200 bg-amber-50 p-4">
              <p className="text-xs text-amber-800 uppercase font-semibold">Medium Severity</p>
              <p className="text-2xl font-bold text-amber-800 mt-1">{audit.findings_by_severity.medium || 0}</p>
            </div>
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
              <p className="text-xs text-slate-600 uppercase font-semibold">Low Severity</p>
              <p className="text-2xl font-bold text-slate-700 mt-1">{audit.findings_by_severity.low || 0}</p>
            </div>
          </div>

          <div className="space-y-4">
            {audit.findings.map((f) => (
              <div key={f.rule_id} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs font-semibold text-slate-500">{f.rule_id}</span>
                    <h3 className="text-base font-semibold text-slate-900">{f.rule_name}</h3>
                  </div>
                  <span className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold uppercase ${sevStyle(f.severity)}`}>
                    {f.severity}
                  </span>
                </div>
                <p className="text-sm text-slate-700">{f.description}</p>
                <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
                  <p className="text-xs font-semibold text-slate-500 mb-1">Affected Records</p>
                  <pre className="text-xs text-slate-800 overflow-x-auto">
                    {JSON.stringify(f.affected_records, null, 2)}
                  </pre>
                </div>
                <p className="text-xs text-blue-800 bg-blue-50 border border-blue-100 rounded-lg p-2.5">
                  <strong>Recommendation:</strong> {f.recommendation}
                </p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
