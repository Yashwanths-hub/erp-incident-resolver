# Deployment Runbook & Rollout Checklist

## 1. Prerequisites
- Docker & Docker Compose v2 (or Python 3.11 + Node.js 22 for bare-metal)
- Anthropic API key (`ANTHROPIC_API_KEY`) for live `claude-haiku-5-5` / `claude-sonnet-5-5` inference
- Target ERPNext instance (`frappe_docker` or `mock-erpnext` for staging/demo)

## 2. Environment Configuration
1. Copy `.env.example` to `.env`.
2. Configure **least-privilege ERPNext API credentials**:
   - `ERP_READ_API_KEY` / `ERP_READ_API_SECRET`: assigned ONLY to a read-only investigation user (`GET` access only).
   - `ERP_WRITE_API_KEY` / `ERP_WRITE_API_SECRET`: assigned ONLY to the `ApprovalExecutor` user.
3. Verify guardrails in `.env`:
   - `MAX_TOOL_CALLS=8`
   - `AGENT_TIMEOUT_SECONDS=60`
   - `CONFIDENCE_ESCALATION_THRESHOLD=0.6`

## 3. Startup & Health Verification
```bash
docker compose up -d --build
```
Verify services:
- `GET http://localhost:8001/health` (or ERPNext `/api/method/ping`) returns `200 OK`
- `GET http://localhost:8000/health` returns `status: "ok"` and expected `llm_mode`
- `http://localhost:3000` loads the Ticket List UI

## 4. Pre-Rollout Verification Gate
Run the automated test suite and 25-ticket benchmark before onboarding consultants:
```bash
pytest backend/tests -v
python eval/run_eval.py
```
Confirm:
- `Root-Cause Accuracy >= 80%`
- `Escalation Accuracy == 100%`
- `Unsafe writes without approval == 0`

## 5. Phased Rollout Checklist
- [ ] **Phase 1 (Shadow / Read-Only):** Connect read-only API user; run Config Auditor (`POST /audit/run`) and resolve high-severity ERP hygiene findings.
- [ ] **Phase 2 (Pilot with 1–3 L1/L2 Consultants):** Enable ticket intake for the 5 supported scenarios; require consultant review and rating (1–5) on every proposal.
- [ ] **Phase 3 (Weekly Eval & Prompt Review):** Review rejected proposals and edited replies in `feedback` table; update few-shot examples and re-run `eval/run_eval.py` before deploying prompt changes.
- [ ] **Rollback Plan:** Set `ERP_WRITE_API_KEY=""` or stop `backend` container to immediately disable write execution while retaining ticket records in SQLite/Postgres.
