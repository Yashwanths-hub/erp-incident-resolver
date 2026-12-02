"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { createTicket } from "@/lib/api";

const PRESETS = [
  {
    label: "Scenario 1: Credit Limit (SINV-0007)",
    title: "Cannot submit Sales Invoice SINV-0007",
    description: "I tried to submit Sales Invoice SINV-0007 for Acme Retail Pvt Ltd and ERPNext blocked submission.",
    reporter: "Priya",
    erp_document_id: "SINV-0007",
  },
  {
    label: "Scenario 2: Insufficient Stock (SO-0012)",
    title: "Delivery Note fails for Sales Order SO-0012",
    description: "Trying to create a Delivery Note from Sales Order SO-0012 fails with insufficient stock in Stores - MD.",
    reporter: "Arjun",
    erp_document_id: "SO-0012",
  },
  {
    label: "Scenario 3: Missing Role (Purchase Order)",
    title: "I cannot open Purchase Order list",
    description: "User priya@minidodge.io gets a Not Permitted error when opening Purchase Order.",
    reporter: "Priya",
    erp_document_id: "",
  },
  {
    label: "Scenario 4: Frozen Accounts (JV-2026-0041)",
    title: "Cannot post journal entry dated last month",
    description: "Attempting to post Journal Entry JV-2026-0041 dated 2026-11-15 fails with period frozen error.",
    reporter: "Priya",
    erp_document_id: "JV-2026-0041",
  },
  {
    label: "Scenario 5: Valuation Rate (ITM-100)",
    title: "Item ITM-100 missing valuation rate error",
    description: "Stock entry for ITM-100 fails because valuation rate is missing and there is no incoming stock.",
    reporter: "Warehouse Ops",
    erp_document_id: "ITM-100",
  },
  {
    label: "Escalation: Vague / Out of Scope",
    title: "Something is broken in ERP",
    description: "It did not work when I clicked the button this morning. Please fix urgently.",
    reporter: "User A",
    erp_document_id: "",
  },
];

export default function NewTicketPage() {
  const router = useRouter();
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [reporter, setReporter] = useState("Priya");
  const [erpDocId, setErpDocId] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const created = await createTicket({
        title,
        description,
        reporter,
        erp_document_id: erpDocId.trim() || null,
      });
      router.push(`/tickets/${created.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit ticket");
      setSubmitting(false);
    }
  }

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Submit ERP Incident Ticket</h1>
        <p className="text-sm text-slate-600 mt-1">
          The agent automatically triages the ticket, queries ERPNext via read-only tools, and proposes a fix for approval.
        </p>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-4">
        <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
          Quick Demo Presets (MVP Scenarios)
        </p>
        <div className="flex flex-wrap gap-2">
          {PRESETS.map((p) => (
            <button
              key={p.label}
              type="button"
              onClick={() => {
                setTitle(p.title);
                setDescription(p.description);
                setReporter(p.reporter);
                setErpDocId(p.erp_document_id);
              }}
              className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-blue-50 hover:border-blue-300 hover:text-blue-700 transition"
            >
              {p.label}
            </button>
          ))}
        </div>
      </div>

      <form onSubmit={handleSubmit} className="rounded-xl border border-slate-200 bg-white p-6 space-y-4 shadow-sm">
        {error && (
          <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">{error}</div>
        )}

        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1">Incident Title</label>
          <input
            required
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="e.g., Cannot submit Sales Invoice SINV-0007"
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1">Description</label>
          <textarea
            required
            rows={4}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Describe what failed, any error message, and the affected user or item..."
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none"
          />
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">Reporter Name</label>
            <input
              required
              value={reporter}
              onChange={(e) => setReporter(e.target.value)}
              placeholder="Priya"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">
              ERP Document ID <span className="text-slate-400 font-normal">(optional)</span>
            </label>
            <input
              value={erpDocId}
              onChange={(e) => setErpDocId(e.target.value)}
              placeholder="e.g., SINV-0007, SO-0012, ITM-100"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none"
            />
          </div>
        </div>

        <div className="pt-2 flex justify-end gap-3">
          <button
            type="button"
            onClick={() => router.push("/")}
            className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={submitting}
            className="rounded-lg bg-blue-600 px-5 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
          >
            {submitting ? "Investigating in ERPNext..." : "Submit & Investigate"}
          </button>
        </div>
      </form>
    </div>
  );
}
