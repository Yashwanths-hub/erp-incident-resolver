# Connecting to Real ERPNext via `frappe_docker`

By default, `docker-compose.yml` starts `mock-erpnext` on port `8001`, which implements the exact Frappe/ERPNext `/api/resource/<DocType>` REST contract and token authentication so you can run and test immediately.

To point Mini Dodge AI at a live ERPNext instance running in `frappe_docker`:

1. **Start ERPNext via `frappe_docker`:**
   ```bash
   git clone https://github.com/frappe/frappe_docker.git
   cd frappe_docker
   docker compose -f pwd.yml up -d
   ```
   Wait until `http://localhost:8080` shows the ERPNext login screen (`Administrator` / `admin`), then complete the Setup Wizard with demo company data (`Mini Dodge Corp`).

2. **Create two least-privilege API users inside ERPNext:**
   - **Read-only investigation user** (`agent-reader@minidodge.io`):
     - Roles: `Accounts User` (read-only via Role Permission Manager or custom read-only profile), `Sales User`, `Stock User`, `Purchase User`, `System Manager` read-only or `Desk User`. Ensure write/create/submit/delete are unchecked for this user's dedicated `Agent Read Only` role.
     - Generate API Key & Secret under **User -> API Access -> Generate Keys** and put them in `ERP_READ_API_KEY` / `ERP_READ_API_SECRET`.
   - **Limited write approval executor user** (`approval-executor@minidodge.io`):
     - Roles: `Accounts Manager`, `Stock User`, `System Manager` (scoped only to Customer, Material Request, User roles, Accounts Settings, Item valuation rate).
     - Generate API Key & Secret and put them in `ERP_WRITE_API_KEY` / `ERP_WRITE_API_SECRET`.

3. **Seed the 5 demo scenarios in ERPNext:**
   - **Scenario 1:** Customer `CUST-001` with `credit_limit = 100000`, submitted `SINV-0006` (`outstanding_amount = 90000`), draft `SINV-0007` (`grand_total = 45000`).
   - **Scenario 2:** Sales Order `SO-0012` for 50 units of `ITM-200` from `Stores - MD` (Bin qty = 12), while `Main Warehouse - MD` has 80 units.
   - **Scenario 3:** User `priya@minidodge.io` with only `Accounts User` and `Employee` roles (lacks `Purchase User`).
   - **Scenario 4:** `Accounts Settings.acc_frozen_upto` set to `2026-11-30` and draft Journal Entry `JV-2026-0041` dated `2026-11-15`.
   - **Scenario 5:** Item `ITM-100` with `valuation_rate = 0` and no Stock Ledger Entries.

4. **Point the backend to ERPNext:**
   Set `ERP_BASE_URL=http://host.docker.internal:8080` (or your `frappe_docker` frontend URL) in `.env` and restart the `backend` service.
