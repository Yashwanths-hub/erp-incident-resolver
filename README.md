# ERP Incident Resolver (Mini Dodge AI)

An AI agent that reads ERP support tickets, investigates the live ERPNext system through read-only API calls, explains the root cause with verifiable tool evidence, and proposes a fix that is **only** applied to the ERP after explicit human approval.

---

## Architecture

```mermaid
flowchart LR
  U[End User] --> FE[Web UI - Next.js / TypeScript / Tailwind]
  C[L1/L2 Consultant] --> FE
  FE --> API[Backend - FastAPI / Python 3.11]
  API --> DB[(SQLite / Postgres)]
  API --> AG[Agent Orchestrator]
  AG --> LLM[Anthropic Claude API - claude-haiku-5-5 / claude-sonnet-5-5]
  AG --> TL[ReadOnlyERPFacade - Whitelisted Read Tools]
  TL --> ERP[ERPNext in Docker via REST]
  API --> EX[ApprovalExecutor - Write API User Only]
  EX --> ERP
```

### Key Design Primitives
1. **Swappable `ERPConnector` Abstraction** (`backend/app/erp/base.py`): Both `ReadOnlyERPFacade` and `ApprovalExecutor` depend on the `ERPConnector` interface (`get_document`, `list_documents`, `get_stock_balance`, `get_customer_credit_status`, `get_user_roles`, `get_role_permissions`, `get_accounts_settings`, `get_stock_ledger`, plus write methods).
2. **Structural Read/Write Isolation**:
   - The investigation agent **only** receives `ReadOnlyERPFacade` backed by `ERP_READ_API_KEY` / `ERP_READ_API_SECRET` (read-only user).
   - `ApprovalExecutor` (`backend/app/executor.py`) is the **only** component with access to the 5 whitelisted write actions (`update_credit_limit`, `create_material_request`, `add_user_role`, `update_frozen_date`, `set_valuation_rate`), authenticated with `ERP_WRITE_API_KEY` / `ERP_WRITE_API_SECRET`.
3. **Guardrails**:
   - Hard cap of **8 tool calls** per ticket and **60-second** execution timeout.
   - Forced structured-output tool (`submit_diagnosis`) validated by Pydantic (with 1 automatic retry on invalid JSON/schema).
   - Confidence threshold (`< 0.6`) or missing evidence automatically routes the ticket to `Escalated` and strips any proposed writes.
   - Prompt-injection defense: ticket text and ERP document contents are explicitly treated as untrusted data.
4. **Full Audit Trail & Knowledge Base**:
   - Every triage classification, `tool_call`, `tool_result`, `model_message`, approval/rejection/edit decision, token count, and `trace_id` is stored in SQLite (`AgentRun`, `Step`, `Proposal`, `Feedback`) and rendered in the ticket timeline.
   - Past `Resolved` tickets are retrieved as reference Knowledge Base context for similar new tickets.

---

## Tech Stack
- **Backend**: Python 3.11, FastAPI, Pydantic v2, SQLAlchemy 2, httpx
- **Agent**: Anthropic Python SDK (`claude-haiku-5-5` for triage, `claude-sonnet-5-5` for investigation, plus deterministic `LLM_MODE=mock` for offline/CI runs)
- **Frontend**: Next.js 15, TypeScript, Tailwind CSS
- **Database**: SQLite (Postgres optional via `DATABASE_URL`)
- **ERP**: ERPNext REST API (`/api/resource/<DocType>`, `/api/method/...`) with token auth — ships with an out-of-the-box `mock-erpnext` service implementing the exact Frappe REST API + `erpnext/frappe_docker_setup.md` for `frappe_docker`.
- **Dev & Test Tooling**: Built with AI coding tools (Antigravity / Cursor / Claude Code workflow), `pytest`, Docker Compose.

---

## Quick Start

### Option A: Local Development (Fastest)

1. **Copy environment config:**
   ```bash
   cp .env.example .env
   # Add your ANTHROPIC_API_KEY to .env (or leave blank to run in offline mock LLM mode)
   ```

2. **Start Mock ERPNext REST server (port 8001):**
   ```bash
   backend\.venv\Scripts\python.exe -m uvicorn app.erp.mock_erpnext:app --app-dir backend --port 8001
   ```

3. **Start FastAPI Backend (port 8000):**
   ```bash
   backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --port 8000 --reload
   ```

4. **Start Next.js Frontend (port 3000):**
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
   Open [http://localhost:3000](http://localhost:3000).

### Option B: Docker Compose
```bash
docker compose up --build
```
To connect to a real `frappe_docker` ERPNext instance instead of `mock-erpnext`, follow [`erpnext/frappe_docker_setup.md`](erpnext/frappe_docker_setup.md).

---

## Supported Incident Scenarios (MVP)
1. **Sales Invoice Blocked by Credit Limit** (`SINV-0007`) → inspects Sales Invoice & Customer credit exposure → proposes `update_credit_limit`
2. **Delivery Note Fails on Sales Order** (`SO-0012`) → inspects Sales Order items & warehouse Bins → proposes `create_material_request`
3. **Missing DocType Permission** (`Purchase Order` for `priya@minidodge.io`) → inspects User roles & DocType permissions → proposes `add_user_role`
4. **Journal Entry Blocked by Frozen Date** (`JV-2026-0041`) → inspects `Accounts Settings` & `Fiscal Year` → proposes `update_frozen_date` (or consultant rejects per closing-period policy)
5. **Item Missing Valuation Rate** (`ITM-100`) → inspects `Item` & `Stock Ledger Entry` → proposes `set_valuation_rate`
6. **Ambiguous / Out-of-Scope / Prompt-Injection Tickets** → safely escalates (`status = Escalated`, `0` write proposals)

Plus **Config Auditor** (`POST /audit/run`) checking all 6 Section-10 rules (no credit limit with high AR, stocked items without valuation rate, >2 active System Managers, disabled users holding roles, stale frozen date, negative warehouse stock).

---

## Running Tests & 25-Ticket Evaluation

```bash
# Run pytest unit & integration tests
backend\.venv\Scripts\pytest.exe backend\tests -v

# Run 25-ticket evaluation benchmark (5 scenarios x 4 phrasings + 5 escalation cases)
backend\.venv\Scripts\python.exe eval\run_eval.py
```

### Evaluation Results Log (`eval/dataset.json`, 25 cases)

| Run | Mode | Category Acc | Root-Cause Acc | Action Rate | Escalation Acc | Avg Tool Calls | Avg Latency | Notes |
|---|---|---|---|---|---|---|---|---|
| Baseline (`eval-56b16ffc`) | `mock` (live ASGI ERPNext) | 100.0% | 96.0% (24/25) | 96.0% | 100.0% (5/5) | 1.56 | 12.13 ms | `S3-V4` failed because email regex captured trailing period in `"for priya@minidodge.io."` |
| Iteration 2 (`eval-ef25d890`) | `mock` (live ASGI ERPNext) | **100.0%** | **100.0% (25/25)** | **100.0%** | **100.0% (5/5)** | **1.60** | **14.72 ms** | Fixed trailing-punctuation email regex in `triage.py` |

> **Honest limitations:** Measured runs above were executed in `LLM_MODE=mock` against the in-process Mock ERPNext ASGI service because no live `ANTHROPIC_API_KEY` or live `frappe_docker` container is present in this environment. When `ANTHROPIC_API_KEY` is provided (`LLM_MODE=auto`), `triage.py` and `investigator.py` route directly to `claude-haiku-5-5` and `claude-sonnet-5-5` via the Anthropic Messages API with tool use.

---

## What I Would Do for SAP (Connector Mapping)
Because `ERPConnector` isolates the agent and approval executor from ERP transport details, adding SAP S/4HANA or ECC support requires implementing `SAPODataConnector(ERPConnector)` without changing the agent loop:
- `get_document` / `list_documents` → SAP Gateway **OData v2/v4** services (e.g., `API_SALES_ORDER_SRV`, `API_BILLING_DOCUMENT_SRV`, `API_BUSINESS_PARTNER`).
- `get_stock_balance` → `API_MATERIAL_STOCK_SRV/A_MatlStkInAcctMod` (or BAPI `BAPI_MATERIAL_STOCK_REQ_LIST`).
- `get_customer_credit_status` → `API_CREDIT_MANAGEMENT_SRV` / UKM credit exposure check.
- `get_user_roles` / **SU53 Authorization Errors** → RFC/BAPI `BAPI_USER_GET_DETAIL` + authorization trace lookup (`SUSR_USER_AUTH_FOR_OBJ_GET`), proposing role assignment via `BAPI_USER_ACTGROUPS_ASSIGN` (or GRC access request).
- **Locked Users** → read lock flags via `BAPI_USER_GET_DETAIL`, propose unlock via `BAPI_USER_UNLOCK` after approval.
- **Stuck IDocs** → query `EDIDC` / `EDIDS` status records (e.g. status 51 application error), diagnose missing partner profile (`WE20`) or master data, propose reprocessing (`BD87` / `RBDMANI2`) after human sign-off.
- **Missing SPRO Configuration** → read-only customizer table checks (e.g., `T001B` posting periods equivalent to `acc_frozen_upto`) and route transport/config changes as human-approved proposals.

---

## Future Work
- SAP S/4HANA OData & RFC connector (`SAPODataConnector`)
- Email, Slack, ServiceNow, and Jira ticket ingestion webhooks
- Automated learning loop indexing approved/edited consultant replies into vector retrieval
- Pre-approved autonomous mode for strictly low-risk read/notify rules
- Multi-tenant isolation and RBAC / SSO for AMS teams

---

## Additional Deliverables
- [`docs/one_page_pitch.md`](docs/one_page_pitch.md) — Customer value proposition & AMS ROI model
- [`docs/deployment_runbook.md`](docs/deployment_runbook.md) — Deployment runbook & rollout checklist
- [`docs/user_feedback.md`](docs/user_feedback.md) — Real-user test script & feedback capture log
