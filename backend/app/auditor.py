"""Config Auditor implementing the 6 ERP health rules in Section 10 of the PRD."""

from datetime import datetime, timezone
from typing import Any, Dict, List

from app.config import Settings
from app.erp.base import ERPConnector
from app.schemas import AuditFindingOut, AuditRunOut


async def run_config_audit(connector: ERPConnector, settings: Settings) -> AuditRunOut:
    """Scan ERPNext configuration and balances against the 6 Section-10 audit rules."""
    findings: List[AuditFindingOut] = []

    customers = await connector.list_documents("Customer", limit=100)
    invoices = await connector.list_documents(
        "Sales Invoice", filters={"docstatus": 1}, limit=100
    )
    items = await connector.list_documents("Item", limit=100)
    bins = await connector.list_documents("Bin", limit=200)
    users = await connector.list_documents("User", limit=100)
    acct_info = await connector.get_accounts_settings()

    # Rule 1: Customers with no credit limit set while having large outstanding invoices
    outstanding_by_customer: Dict[str, float] = {}
    for inv in invoices:
        cust = inv.get("customer")
        if cust:
            outstanding_by_customer[cust] = outstanding_by_customer.get(cust, 0.0) + float(
                inv.get("outstanding_amount") or 0.0
            )

    no_limit_risks = []
    for cust in customers:
        cid = cust.get("name")
        limit = float(cust.get("credit_limit") or 0.0)
        if not limit and isinstance(cust.get("credit_limits"), list) and cust["credit_limits"]:
            limit = float(cust["credit_limits"][0].get("credit_limit") or 0.0)
        out_amt = outstanding_by_customer.get(cid, 0.0)
        if limit <= 0 and out_amt >= 50000.0:
            no_limit_risks.append(
                {
                    "customer": cid,
                    "customer_name": cust.get("customer_name"),
                    "credit_limit": limit,
                    "outstanding_amount": out_amt,
                }
            )
    if no_limit_risks:
        findings.append(
            AuditFindingOut(
                rule_id="AUDIT-01",
                rule_name="Customers with no credit limit and large outstanding invoices",
                severity="high",
                description="Customers have >= 50,000 in submitted outstanding invoices with no credit limit configured.",
                affected_records=no_limit_risks,
                recommendation="Set an explicit credit limit on each affected Customer or enable credit controller checks.",
            )
        )

    # Rule 2: Items with stock but no valuation rate
    qty_by_item: Dict[str, float] = {}
    for b in bins:
        ic = b.get("item_code")
        if ic:
            qty_by_item[ic] = qty_by_item.get(ic, 0.0) + float(b.get("actual_qty") or 0.0)

    stock_no_val = []
    for item in items:
        ic = item.get("item_code") or item.get("name")
        val_rate = float(item.get("valuation_rate") or 0.0)
        stock_qty = qty_by_item.get(ic, 0.0)
        if stock_qty > 0 and val_rate <= 0:
            stock_no_val.append(
                {
                    "item_code": ic,
                    "item_name": item.get("item_name"),
                    "stock_qty": stock_qty,
                    "valuation_rate": val_rate,
                }
            )
    if stock_no_val:
        findings.append(
            AuditFindingOut(
                rule_id="AUDIT-02",
                rule_name="Items with stock on hand but zero valuation rate",
                severity="high",
                description="Stocked items lack a valuation rate, risking COGS miscalculation and stock ledger posting errors.",
                affected_records=stock_no_val,
                recommendation="Set a valid valuation_rate on Item master or verify incoming Purchase Receipt rates.",
            )
        )

    # Rule 3: Users with System Manager role (flag if more than N)
    sys_managers = []
    for u in users:
        roles = [r.get("role") if isinstance(r, dict) else r for r in (u.get("roles") or [])]
        if "System Manager" in roles and bool(u.get("enabled", 1)):
            sys_managers.append({"user": u.get("name"), "full_name": u.get("full_name")})
    if len(sys_managers) > settings.max_system_managers:
        findings.append(
            AuditFindingOut(
                rule_id="AUDIT-03",
                rule_name=f"Too many active System Manager users (> {settings.max_system_managers})",
                severity="medium",
                description=f"Found {len(sys_managers)} active users with System Manager privilege (threshold: {settings.max_system_managers}).",
                affected_records=sys_managers,
                recommendation="Restrict System Manager to break-glass admin accounts and move operational leads to module-specific roles.",
            )
        )

    # Rule 4: Disabled users who still hold active roles
    disabled_with_roles = []
    for u in users:
        if not bool(u.get("enabled", 1)):
            roles = [r.get("role") if isinstance(r, dict) else r for r in (u.get("roles") or [])]
            if roles:
                disabled_with_roles.append(
                    {"user": u.get("name"), "enabled": u.get("enabled"), "roles": roles}
                )
    if disabled_with_roles:
        findings.append(
            AuditFindingOut(
                rule_id="AUDIT-04",
                rule_name="Disabled users still holding active roles",
                severity="medium",
                description="Deactivated user accounts retain ERP role assignments, violating clean offboarding hygiene.",
                affected_records=disabled_with_roles,
                recommendation="Strip assigned roles from disabled users during offboarding.",
            )
        )

    # Rule 5: Accounts frozen date older than the current fiscal period start
    acct_settings = acct_info.get("accounts_settings", {})
    fiscal_years = acct_info.get("fiscal_years", [])
    frozen_upto = acct_settings.get("acc_frozen_upto")
    period_start = acct_settings.get("current_period_start") or (
        fiscal_years[0].get("year_start_date") if fiscal_years else None
    )
    if frozen_upto and period_start and str(frozen_upto) < str(period_start):
        findings.append(
            AuditFindingOut(
                rule_id="AUDIT-05",
                rule_name="Accounts frozen date older than current fiscal period start",
                severity="low",
                description=f"acc_frozen_upto ({frozen_upto}) is older than the current fiscal period start ({period_start}).",
                affected_records=[
                    {"acc_frozen_upto": frozen_upto, "current_period_start": period_start}
                ],
                recommendation="Verify month-end close status and align acc_frozen_upto with closed accounting periods.",
            )
        )

    # Rule 6: Warehouses with negative stock
    neg_bins = []
    for b in bins:
        qty = float(b.get("actual_qty") or 0.0)
        if qty < 0:
            neg_bins.append(
                {
                    "warehouse": b.get("warehouse"),
                    "item_code": b.get("item_code"),
                    "actual_qty": qty,
                }
            )
    if neg_bins:
        findings.append(
            AuditFindingOut(
                rule_id="AUDIT-06",
                rule_name="Warehouses with negative stock balance",
                severity="high",
                description="Negative Bin quantities detected, indicating unposted receipts or backdated stock issues.",
                affected_records=neg_bins,
                recommendation="Reconcile physical inventory, post missing Purchase Receipts, and disable allow_negative_stock.",
            )
        )

    severity_counts = {"high": 0, "medium": 0, "low": 0}
    for f in findings:
        severity_counts[f.severity] = severity_counts.get(f.severity, 0) + 1

    return AuditRunOut(
        checked_at=datetime.now(timezone.utc),
        total_findings=len(findings),
        findings_by_severity=severity_counts,
        findings=findings,
    )
