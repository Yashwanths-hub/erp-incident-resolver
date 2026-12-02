# One-Page Customer Pitch: ERP Incident Resolver (Mini Dodge AI)

## The Problem
Enterprise AMS (Application Managed Services) teams spend 60–70% of L1/L2 consultant hours on repetitive ERP incidents: blocked invoices, stock-shortage delivery failures, missing DocType/transaction permissions, closed accounting periods, and incomplete item master data. Even when the root cause takes 2 minutes to verify, a human consultant still has to open the ticket, log into the ERP, inspect 3–5 screens, draft an explanation, and apply a routine fix—leading to slow MTTR, high cost per ticket, and inconsistent responses.

## What We Automate
Mini Dodge AI sits between your service desk and your ERP:
1. **Instant Triage:** Categorizes incoming free-text tickets, assigns P1–P4 priority, and extracts document IDs, items, users, and warehouses.
2. **Read-Only Live Investigation:** Runs an audited, tool-using agent loop (hard-capped at 8 read-only API calls) against the live ERP using a dedicated read-only API credential. Every check is recorded in a per-ticket trace timeline.
3. **Plain-Language Root Cause + Evidence:** Explains *why* the failure happened, citing exact ERP records (e.g., current outstanding AR vs. credit limit, bin quantities per warehouse, missing role vs. DocType permissions).
4. **Human-in-the-Loop Fix Execution:** Never mutates ERP state autonomously. Any proposed fix is rendered with the **exact API call preview** (`PUT`/`POST` endpoint and payload). A consultant approves, edits, or rejects in one click, and an isolated executor applies the approved write using a separate scoped credential.
5. **Proactive Config Auditor:** Scans ERP settings on demand to catch risky configurations (zero-valuation stock, negative bins, over-privileged System Managers, disabled users retaining roles) before they generate incidents.

## Estimated Savings for an AMS Team
Assuming a mid-market AMS desk handling **1,000 L1/L2 ERP tickets/month** with an average consultant handle time of **25 minutes/ticket** at a blended loaded cost of **$60/hour** ($25/ticket):
- **Conservative 60% auto-diagnosis rate** (with 1-click consultant approval taking ~3 minutes):
  - Time saved per automated ticket: `25 - 3 = 22 minutes`
  - Monthly hours saved: `600 tickets × 22 min / 60 = 220 consultant hours/month`
  - **Monthly labor savings:** `~$13,200/month` (**~$158,400/year**)
  - **MTTR reduction:** Initial root-cause diagnosis drops from hours in queue to **under 60 seconds**.
  - **Safety guarantee:** **0 unapproved ERP writes**, full audit trail for SOX/ISO compliance.
