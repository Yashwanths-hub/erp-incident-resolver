"""Mock ERPNext REST API server implementing Frappe /api/resource/* endpoints.

Enforces least-privilege token auth:
- read_key_demo:read_secret_demo -> GET only (403 on POST/PUT)
- write_key_demo:write_secret_demo -> GET, POST, PUT allowed

Seeded with ERPNext demo data for all 5 PRD scenarios + Config Auditor rules.
"""

import copy
import json
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, Header, HTTPException, Query, Request

READ_TOKEN = "token read_key_demo:read_secret_demo"
WRITE_TOKEN = "token write_key_demo:write_secret_demo"


def build_initial_seed_data() -> Dict[str, Dict[str, Dict[str, Any]]]:
    """Return fresh demo dataset for ERPNext DocTypes."""
    return {
        "Customer": {
            "CUST-001": {
                "name": "CUST-001",
                "customer_name": "Acme Retail Pvt Ltd",
                "customer_group": "Commercial",
                "territory": "India",
                "credit_limit": 100000.0,
                "credit_limits": [{"company": "Mini Dodge Corp", "credit_limit": 100000.0}],
            },
            "CUST-002": {
                "name": "CUST-002",
                "customer_name": "Global Logistics Ltd",
                "customer_group": "Enterprise",
                "territory": "India",
                "credit_limit": 0.0,
                "credit_limits": [],
            },
            "CUST-003": {
                "name": "CUST-003",
                "customer_name": "Apex Manufacturing Co",
                "customer_group": "Commercial",
                "territory": "India",
                "credit_limit": 250000.0,
                "credit_limits": [{"company": "Mini Dodge Corp", "credit_limit": 250000.0}],
            },
        },
        "Sales Invoice": {
            "SINV-0006": {
                "name": "SINV-0006",
                "customer": "CUST-001",
                "customer_name": "Acme Retail Pvt Ltd",
                "company": "Mini Dodge Corp",
                "posting_date": "2026-11-10",
                "due_date": "2026-11-25",
                "grand_total": 90000.0,
                "outstanding_amount": 90000.0,
                "docstatus": 1,
                "status": "Overdue",
            },
            "SINV-0007": {
                "name": "SINV-0007",
                "customer": "CUST-001",
                "customer_name": "Acme Retail Pvt Ltd",
                "company": "Mini Dodge Corp",
                "posting_date": "2026-12-01",
                "due_date": "2026-12-31",
                "grand_total": 45000.0,
                "outstanding_amount": 45000.0,
                "docstatus": 0,
                "status": "Draft",
                "submit_error": "Credit limit of 100000.0 exceeded for Customer CUST-001 (existing outstanding 90000.0 + invoice 45000.0 = 135000.0).",
            },
            "SINV-0008": {
                "name": "SINV-0008",
                "customer": "CUST-002",
                "customer_name": "Global Logistics Ltd",
                "company": "Mini Dodge Corp",
                "posting_date": "2026-11-05",
                "due_date": "2026-11-20",
                "grand_total": 185000.0,
                "outstanding_amount": 185000.0,
                "docstatus": 1,
                "status": "Overdue",
            },
        },
        "Sales Order": {
            "SO-0012": {
                "name": "SO-0012",
                "customer": "CUST-003",
                "customer_name": "Apex Manufacturing Co",
                "company": "Mini Dodge Corp",
                "transaction_date": "2026-12-01",
                "delivery_date": "2026-12-05",
                "docstatus": 1,
                "status": "To Deliver and Bill",
                "set_warehouse": "Stores - MD",
                "items": [
                    {
                        "item_code": "ITM-200",
                        "item_name": "Steel Bearing 6205",
                        "qty": 50.0,
                        "delivered_qty": 0.0,
                        "warehouse": "Stores - MD",
                        "rate": 400.0,
                    }
                ],
            }
        },
        "Item": {
            "ITM-100": {
                "name": "ITM-100",
                "item_code": "ITM-100",
                "item_name": "Industrial Valve X100",
                "item_group": "Components",
                "stock_uom": "Nos",
                "is_stock_item": 1,
                "valuation_rate": 0.0,
                "standard_rate": 1250.0,
                "allow_negative_stock": 0,
                "item_defaults": [
                    {
                        "company": "Mini Dodge Corp",
                        "default_warehouse": "Stores - MD",
                        "buying_cost_center": "Main - MD",
                    }
                ],
            },
            "ITM-200": {
                "name": "ITM-200",
                "item_code": "ITM-200",
                "item_name": "Steel Bearing 6205",
                "item_group": "Components",
                "stock_uom": "Nos",
                "is_stock_item": 1,
                "valuation_rate": 240.0,
                "standard_rate": 400.0,
                "item_defaults": [
                    {
                        "company": "Mini Dodge Corp",
                        "default_warehouse": "Stores - MD",
                    }
                ],
            },
            "ITM-300": {
                "name": "ITM-300",
                "item_code": "ITM-300",
                "item_name": "Copper Gasket",
                "item_group": "Components",
                "stock_uom": "Nos",
                "is_stock_item": 1,
                "valuation_rate": 0.0,
                "standard_rate": 95.0,
                "item_defaults": [{"company": "Mini Dodge Corp", "default_warehouse": "Main Warehouse - MD"}],
            },
            "ITM-400": {
                "name": "ITM-400",
                "item_code": "ITM-400",
                "item_name": "Hydraulic Hose 2m",
                "item_group": "Components",
                "stock_uom": "Nos",
                "is_stock_item": 1,
                "valuation_rate": 310.0,
                "standard_rate": 450.0,
                "item_defaults": [{"company": "Mini Dodge Corp", "default_warehouse": "Scrap Warehouse - MD"}],
            },
        },
        "Bin": {
            "BIN-0001": {
                "name": "BIN-0001",
                "item_code": "ITM-200",
                "warehouse": "Stores - MD",
                "actual_qty": 12.0,
                "reserved_qty": 0.0,
                "projected_qty": 12.0,
                "valuation_rate": 240.0,
            },
            "BIN-0002": {
                "name": "BIN-0002",
                "item_code": "ITM-200",
                "warehouse": "Main Warehouse - MD",
                "actual_qty": 80.0,
                "reserved_qty": 0.0,
                "projected_qty": 80.0,
                "valuation_rate": 240.0,
            },
            "BIN-0003": {
                "name": "BIN-0003",
                "item_code": "ITM-100",
                "warehouse": "Stores - MD",
                "actual_qty": 0.0,
                "reserved_qty": 0.0,
                "projected_qty": 0.0,
                "valuation_rate": 0.0,
            },
            "BIN-0004": {
                "name": "BIN-0004",
                "item_code": "ITM-300",
                "warehouse": "Main Warehouse - MD",
                "actual_qty": 40.0,
                "reserved_qty": 0.0,
                "projected_qty": 40.0,
                "valuation_rate": 0.0,
            },
            "BIN-0005": {
                "name": "BIN-0005",
                "item_code": "ITM-400",
                "warehouse": "Scrap Warehouse - MD",
                "actual_qty": -5.0,
                "reserved_qty": 0.0,
                "projected_qty": -5.0,
                "valuation_rate": 310.0,
            },
        },
        "Stock Ledger Entry": {
            "SLE-0001": {
                "name": "SLE-0001",
                "item_code": "ITM-200",
                "warehouse": "Main Warehouse - MD",
                "posting_date": "2026-11-01",
                "actual_qty": 80.0,
                "valuation_rate": 240.0,
                "voucher_type": "Purchase Receipt",
                "voucher_no": "MAT-PRE-2026-0001",
            },
            "SLE-0002": {
                "name": "SLE-0002",
                "item_code": "ITM-200",
                "warehouse": "Stores - MD",
                "posting_date": "2026-11-12",
                "actual_qty": 12.0,
                "valuation_rate": 240.0,
                "voucher_type": "Stock Entry",
                "voucher_no": "MAT-STE-2026-0004",
            },
        },
        "User": {
            "priya@minidodge.io": {
                "name": "priya@minidodge.io",
                "email": "priya@minidodge.io",
                "full_name": "Priya Sharma",
                "enabled": 1,
                "roles": [{"role": "Accounts User"}, {"role": "Employee"}],
            },
            "arjun@minidodge.io": {
                "name": "arjun@minidodge.io",
                "email": "arjun@minidodge.io",
                "full_name": "Arjun Mehta",
                "enabled": 1,
                "roles": [{"role": "Purchase User"}, {"role": "Stock User"}, {"role": "Employee"}],
            },
            "admin@minidodge.io": {
                "name": "admin@minidodge.io",
                "email": "admin@minidodge.io",
                "full_name": "System Admin",
                "enabled": 1,
                "roles": [{"role": "System Manager"}],
            },
            "ops1@minidodge.io": {
                "name": "ops1@minidodge.io",
                "email": "ops1@minidodge.io",
                "full_name": "Ops Lead 1",
                "enabled": 1,
                "roles": [{"role": "System Manager"}, {"role": "Stock Manager"}],
            },
            "ops2@minidodge.io": {
                "name": "ops2@minidodge.io",
                "email": "ops2@minidodge.io",
                "full_name": "Ops Lead 2",
                "enabled": 1,
                "roles": [{"role": "System Manager"}, {"role": "Accounts Manager"}],
            },
            "former.employee@minidodge.io": {
                "name": "former.employee@minidodge.io",
                "email": "former.employee@minidodge.io",
                "full_name": "Former Employee",
                "enabled": 0,
                "roles": [{"role": "Sales User"}, {"role": "Accounts User"}],
            },
        },
        "Custom DocPerm": {
            "PERM-PO-1": {
                "name": "PERM-PO-1",
                "parent": "Purchase Order",
                "role": "Purchase User",
                "read": 1,
                "write": 1,
                "create": 1,
                "submit": 0,
                "cancel": 0,
            },
            "PERM-PO-2": {
                "name": "PERM-PO-2",
                "parent": "Purchase Order",
                "role": "Purchase Manager",
                "read": 1,
                "write": 1,
                "create": 1,
                "submit": 1,
                "cancel": 1,
            },
            "PERM-PO-3": {
                "name": "PERM-PO-3",
                "parent": "Purchase Order",
                "role": "Stock User",
                "read": 1,
                "write": 0,
                "create": 0,
                "submit": 0,
                "cancel": 0,
            },
            "PERM-SINV-1": {
                "name": "PERM-SINV-1",
                "parent": "Sales Invoice",
                "role": "Accounts User",
                "read": 1,
                "write": 1,
                "create": 1,
                "submit": 1,
                "cancel": 0,
            },
        },
        "DocType": {
            "Purchase Order": {
                "name": "Purchase Order",
                "module": "Buying",
                "permissions": [
                    {"role": "Purchase User", "read": 1, "write": 1, "create": 1, "submit": 0},
                    {"role": "Purchase Manager", "read": 1, "write": 1, "create": 1, "submit": 1},
                ],
            }
        },
        "Accounts Settings": {
            "Accounts Settings": {
                "name": "Accounts Settings",
                "acc_frozen_upto": "2026-11-30",
                "frozen_accounts_modifier": "Accounts Manager",
                "current_period_start": "2026-12-01",
                "credit_controller": "Accounts Manager",
                "book_asset_depreciation_entry_automatically": 1,
            }
        },
        "Fiscal Year": {
            "FY 2026-2027": {
                "name": "FY 2026-2027",
                "year_start_date": "2026-04-01",
                "year_end_date": "2027-03-31",
                "disabled": 0,
                "is_short_year": 0,
            }
        },
        "Journal Entry": {
            "JV-2026-0041": {
                "name": "JV-2026-0041",
                "company": "Mini Dodge Corp",
                "posting_date": "2026-11-15",
                "voucher_type": "Journal Entry",
                "total_debit": 15000.0,
                "total_credit": 15000.0,
                "docstatus": 0,
                "status": "Draft",
                "remark": "Month-end accrual adjustment",
            }
        },
        "Material Request": {},
        "Warehouse": {
            "Stores - MD": {"name": "Stores - MD", "company": "Mini Dodge Corp", "is_group": 0},
            "Main Warehouse - MD": {"name": "Main Warehouse - MD", "company": "Mini Dodge Corp", "is_group": 0},
            "Scrap Warehouse - MD": {"name": "Scrap Warehouse - MD", "company": "Mini Dodge Corp", "is_group": 0},
        },
    }


def create_mock_erpnext_app() -> FastAPI:
    app = FastAPI(title="Mock ERPNext REST Service", version="1.0.0")
    store: Dict[str, Dict[str, Dict[str, Any]]] = build_initial_seed_data()
    mr_counter = {"seq": 1}

    def _authenticate(authorization: Optional[str], write_required: bool) -> None:
        if not authorization:
            raise HTTPException(status_code=401, detail="Missing Authorization header")
        if authorization == WRITE_TOKEN:
            return
        if authorization == READ_TOKEN:
            if write_required:
                raise HTTPException(
                    status_code=403,
                    detail="Read-only API user is not permitted to perform write operations",
                )
            return
        raise HTTPException(status_code=401, detail="Invalid ERPNext API token")

    @app.get("/health")
    async def health() -> Dict[str, str]:
        return {"status": "ok", "service": "mock-erpnext"}

    @app.post("/api/method/reset_demo_data")
    async def reset_demo_data(authorization: Optional[str] = Header(default=None)) -> Dict[str, str]:
        _authenticate(authorization, write_required=True)
        store.clear()
        store.update(build_initial_seed_data())
        mr_counter["seq"] = 1
        return {"message": "Demo data reset"}

    @app.get("/api/resource/{doctype}")
    async def list_documents(
        doctype: str,
        filters: Optional[str] = Query(default=None),
        fields: Optional[str] = Query(default=None),
        limit_page_length: int = Query(default=20),
        authorization: Optional[str] = Header(default=None),
    ) -> Dict[str, Any]:
        _authenticate(authorization, write_required=False)
        docs = list(store.get(doctype, {}).values())

        if filters:
            try:
                filter_obj = json.loads(filters)
            except json.JSONDecodeError as exc:
                raise HTTPException(status_code=400, detail=f"Invalid filters JSON: {exc}") from exc
            if isinstance(filter_obj, dict):
                filtered = []
                for doc in docs:
                    match = True
                    for k, v in filter_obj.items():
                        if doc.get(k) != v:
                            match = False
                            break
                    if match:
                        filtered.append(doc)
                docs = filtered

        docs = docs[: max(1, min(limit_page_length, 200))]

        if fields:
            try:
                field_list = json.loads(fields)
            except json.JSONDecodeError as exc:
                raise HTTPException(status_code=400, detail=f"Invalid fields JSON: {exc}") from exc
            if isinstance(field_list, list):
                docs = [{f: doc.get(f) for f in field_list if f in doc} for doc in docs]

        return {"data": copy.deepcopy(docs)}

    @app.get("/api/resource/{doctype}/{name}")
    async def get_document(
        doctype: str,
        name: str,
        authorization: Optional[str] = Header(default=None),
    ) -> Dict[str, Any]:
        _authenticate(authorization, write_required=False)
        doctype_docs = store.get(doctype, {})
        if name not in doctype_docs:
            raise HTTPException(status_code=404, detail=f"{doctype} '{name}' not found")
        return {"data": copy.deepcopy(doctype_docs[name])}

    @app.post("/api/resource/{doctype}")
    async def create_document(
        doctype: str,
        request: Request,
        authorization: Optional[str] = Header(default=None),
    ) -> Dict[str, Any]:
        _authenticate(authorization, write_required=True)
        body = await request.json()
        doctype_docs = store.setdefault(doctype, {})
        name = body.get("name")
        if not name:
            prefix = "MAT-MR" if doctype == "Material Request" else doctype.upper().replace(" ", "-")[:6]
            name = f"{prefix}-2026-{mr_counter['seq']:04d}"
            mr_counter["seq"] += 1
        doc = {"name": name, "doctype": doctype, **body}
        doctype_docs[name] = doc
        return {"data": copy.deepcopy(doc)}

    @app.put("/api/resource/{doctype}/{name}")
    async def update_document(
        doctype: str,
        name: str,
        request: Request,
        authorization: Optional[str] = Header(default=None),
    ) -> Dict[str, Any]:
        _authenticate(authorization, write_required=True)
        doctype_docs = store.get(doctype, {})
        if name not in doctype_docs:
            raise HTTPException(status_code=404, detail=f"{doctype} '{name}' not found")
        body = await request.json()
        doc = doctype_docs[name]
        doc.update(body)
        # Keep nested credit_limits synced on Customer
        if doctype == "Customer" and "credit_limit" in body:
            doc["credit_limits"] = [{"company": "Mini Dodge Corp", "credit_limit": float(body["credit_limit"])}]
        return {"data": copy.deepcopy(doc)}

    return app


app = create_mock_erpnext_app()

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8001)
