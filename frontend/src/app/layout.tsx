import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";

export const metadata: Metadata = {
  title: "ERP Incident Resolver — Mini Dodge AI",
  description: "AI-powered L1/L2 ERPNext incident investigation with human-in-the-loop approvals",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-slate-50 text-slate-900 antialiased">
        <header className="border-b border-slate-200 bg-white sticky top-0 z-30">
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 flex h-16 items-center justify-between">
            <div className="flex items-center gap-6">
              <Link href="/" className="flex items-center gap-2 font-semibold text-slate-900">
                <span className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-blue-600 text-white text-sm font-bold">
                  MD
                </span>
                <span>Mini Dodge AI</span>
                <span className="hidden sm:inline-block text-xs font-normal text-slate-500 border border-slate-200 rounded px-2 py-0.5">
                  ERP Incident Resolver
                </span>
              </Link>
              <nav className="flex items-center gap-1 sm:gap-2 text-sm font-medium">
                <Link href="/" className="px-3 py-1.5 rounded-md text-slate-700 hover:bg-slate-100">
                  Tickets
                </Link>
                <Link href="/tickets/new" className="px-3 py-1.5 rounded-md text-slate-700 hover:bg-slate-100">
                  New Ticket
                </Link>
                <Link href="/dashboard" className="px-3 py-1.5 rounded-md text-slate-700 hover:bg-slate-100">
                  Dashboard
                </Link>
                <Link href="/audit" className="px-3 py-1.5 rounded-md text-slate-700 hover:bg-slate-100">
                  Config Audit
                </Link>
                <Link href="/eval" className="px-3 py-1.5 rounded-md text-slate-700 hover:bg-slate-100">
                  Evaluation
                </Link>
              </nav>
            </div>
            <Link
              href="/tickets/new"
              className="rounded-lg bg-blue-600 px-3.5 py-2 text-sm font-medium text-white hover:bg-blue-700 transition"
            >
              + Submit Incident
            </Link>
          </div>
        </header>
        <main className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 py-6">{children}</main>
      </body>
    </html>
  );
}
