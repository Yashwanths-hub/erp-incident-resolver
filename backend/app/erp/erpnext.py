"""ERPNext REST API connector implementation with retry/backoff and least-privilege auth."""

import asyncio
import json
from typing import Any, Dict, List, Optional
from urllib.parse import quote

import httpx

from app.erp.base import ERPConnector, ERPConnectorError, ERPPermissionError
from app.logging_config import get_logger

logger = get_logger(__name__)

RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


class ERPNextConnector(ERPConnector):
    """Connects to ERPNext (frappe_docker or compatible REST server) via token auth."""

    def __init__(
        self,
        base_url: str,
        api_key: str,
        api_secret: str,
        timeout_seconds: float = 10.0,
        max_retries: int = 3,
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.api_secret = api_secret
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self._transport = transport

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"token {self.api_key}:{self.api_secret}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        }

    async def _request(
        self,
        method: str,
        path: str,
        params: Optional[Dict[str, Any]] = None,
        json_body: Optional[Dict[str, Any]] = None,
    ) -> Any:
        url = f"{self.base_url}{path}"
        last_error: Optional[Exception] = None

        for attempt in range(1, self.max_retries + 1):
            try:
                async with httpx.AsyncClient(
                    timeout=self.timeout_seconds, transport=self._transport
                ) as client:
                    response = await client.request(
                        method=method,
                        url=url,
                        headers=self._headers(),
                        params=params,
                        json=json_body,
                    )

                if response.status_code == 403:
                    raise ERPPermissionError(
                        f"ERP permission denied for {method} {path}",
                        status_code=403,
                        detail=response.text,
                    )

                if response.status_code in RETRYABLE_STATUS_CODES:
                    raise ERPConnectorError(
                        f"Transient ERP error {response.status_code} on {method} {path}",
                        status_code=response.status_code,
                        detail=response.text,
                    )

                if response.status_code >= 400:
                    raise ERPConnectorError(
                        f"ERP API error {response.status_code} on {method} {path}: {response.text}",
                        status_code=response.status_code,
                        detail=response.text,
                    )

                payload = response.json()
                if isinstance(payload, dict) and "data" in payload:
                    return payload["data"]
                if isinstance(payload, dict) and "message" in payload:
                    return payload["message"]
                return payload

            except ERPPermissionError:
                raise
            except (httpx.RequestError, ERPConnectorError) as exc:
                last_error = exc
                if (
                    isinstance(exc, ERPConnectorError)
                    and exc.status_code is not None
                    and exc.status_code not in RETRYABLE_STATUS_CODES
                ):
                    raise
                if attempt < self.max_retries:
                    backoff = 0.25 * (2 ** (attempt - 1))
                    logger.warning(
                        f"Retrying ERP request {method} {path} (attempt {attempt}/{self.max_retries})",
                        extra={"extra_data": {"error": str(exc), "backoff_s": backoff}},
                    )
                    await asyncio.sleep(backoff)

        raise ERPConnectorError(f"ERP request failed after {self.max_retries} attempts: {last_error}")

    # --- Read operations ---

    async def get_document(self, doctype: str, name: str) -> Dict[str, Any]:
        encoded_doctype = quote(doctype, safe="")
        encoded_name = quote(name, safe="")
        result = await self._request("GET", f"/api/resource/{encoded_doctype}/{encoded_name}")
        return result if isinstance(result, dict) else {"data": result}

    async def list_documents(
        self,
        doctype: str,
        filters: Optional[Dict[str, Any]] = None,
        fields: Optional[List[str]] = None,
        limit: int = 20,
    ) -> List[Dict[str, Any]]:
        encoded_doctype = quote(doctype, safe="")
        params: Dict[str, Any] = {"limit_page_length": min(max(limit, 1), 100)}
        if filters:
            params["filters"] = json.dumps(filters)
        if fields:
            params["fields"] = json.dumps(fields)
        result = await self._request("GET", f"/api/resource/{encoded_doctype}", params=params)
        return result if isinstance(result, list) else []

    async def get_stock_balance(
        self, item_code: str, warehouse: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        filters: Dict[str, Any] = {"item_code": item_code}
        if warehouse:
            filters["warehouse"] = warehouse
        bins = await self.list_documents(
            doctype="Bin",
            filters=filters,
            fields=["name", "item_code", "warehouse", "actual_qty", "reserved_qty", "projected_qty", "valuation_rate"],
            limit=50,
        )
        return bins

    async def get_customer_credit_status(self, customer: str) -> Dict[str, Any]:
        cust_doc = await self.get_document("Customer", customer)
        invoices = await self.list_documents(
            doctype="Sales Invoice",
            filters={"customer": customer, "docstatus": 1},
            fields=["name", "grand_total", "outstanding_amount", "status", "posting_date"],
            limit=50,
        )
        draft_or_pending = await self.list_documents(
            doctype="Sales Invoice",
            filters={"customer": customer, "docstatus": 0},
            fields=["name", "grand_total", "outstanding_amount", "status", "posting_date"],
            limit=50,
        )
        credit_limit = float(cust_doc.get("credit_limit") or 0.0)
        if not credit_limit and isinstance(cust_doc.get("credit_limits"), list) and cust_doc["credit_limits"]:
            credit_limit = float(cust_doc["credit_limits"][0].get("credit_limit") or 0.0)
        outstanding_total = sum(float(inv.get("outstanding_amount") or 0.0) for inv in invoices)
        return {
            "customer": cust_doc.get("name", customer),
            "customer_name": cust_doc.get("customer_name", customer),
            "credit_limit": credit_limit,
            "total_outstanding": outstanding_total,
            "available_credit": credit_limit - outstanding_total,
            "submitted_invoices": invoices,
            "draft_invoices": draft_or_pending,
        }

    async def get_user_roles(self, user: str) -> Dict[str, Any]:
        user_doc = await self.get_document("User", user)
        raw_roles = user_doc.get("roles", [])
        roles = [r.get("role") if isinstance(r, dict) else r for r in raw_roles]
        return {
            "user": user_doc.get("name", user),
            "full_name": user_doc.get("full_name", user),
            "enabled": bool(user_doc.get("enabled", 1)),
            "roles": [r for r in roles if r],
        }

    async def get_role_permissions(self, doctype: str) -> List[Dict[str, Any]]:
        perms = await self.list_documents(
            doctype="Custom DocPerm",
            filters={"parent": doctype},
            fields=["parent", "role", "read", "write", "create", "submit", "cancel"],
            limit=50,
        )
        if perms:
            return perms
        # Fallback to DocType metadata permissions
        doc = await self.get_document("DocType", doctype)
        return doc.get("permissions", [])

    async def get_accounts_settings(self) -> Dict[str, Any]:
        settings_doc = await self.get_document("Accounts Settings", "Accounts Settings")
        fiscal_years = await self.list_documents(
            doctype="Fiscal Year",
            filters={"disabled": 0},
            fields=["name", "year_start_date", "year_end_date", "is_short_year"],
            limit=10,
        )
        return {
            "accounts_settings": settings_doc,
            "fiscal_years": fiscal_years,
        }

    async def get_stock_ledger(
        self, item_code: str, limit: int = 20
    ) -> List[Dict[str, Any]]:
        return await self.list_documents(
            doctype="Stock Ledger Entry",
            filters={"item_code": item_code},
            fields=["name", "item_code", "warehouse", "posting_date", "actual_qty", "valuation_rate", "voucher_type", "voucher_no"],
            limit=limit,
        )

    # --- Write operations (ONLY called by ApprovalExecutor) ---

    async def update_credit_limit(self, customer: str, new_limit: float) -> Dict[str, Any]:
        encoded_customer = quote(customer, safe="")
        payload = {"credit_limit": float(new_limit)}
        return await self._request("PUT", f"/api/resource/Customer/{encoded_customer}", json_body=payload)

    async def create_material_request(
        self, item: str, qty: float, warehouse: str
    ) -> Dict[str, Any]:
        payload = {
            "doctype": "Material Request",
            "material_request_type": "Material Transfer",
            "schedule_date": "2026-12-05",
            "items": [
                {
                    "item_code": item,
                    "qty": float(qty),
                    "warehouse": warehouse,
                }
            ],
        }
        return await self._request("POST", "/api/resource/Material Request", json_body=payload)

    async def add_user_role(self, user: str, role: str) -> Dict[str, Any]:
        user_doc = await self.get_document("User", user)
        existing_roles = user_doc.get("roles", [])
        role_names = {r.get("role") if isinstance(r, dict) else r for r in existing_roles}
        updated_roles = list(existing_roles)
        if role not in role_names:
            updated_roles.append({"role": role})
        encoded_user = quote(user, safe="")
        return await self._request(
            "PUT", f"/api/resource/User/{encoded_user}", json_body={"roles": updated_roles}
        )

    async def update_frozen_date(self, date: str) -> Dict[str, Any]:
        payload = {"acc_frozen_upto": date}
        return await self._request(
            "PUT", "/api/resource/Accounts Settings/Accounts Settings", json_body=payload
        )

    async def set_valuation_rate(self, item: str, rate: float) -> Dict[str, Any]:
        encoded_item = quote(item, safe="")
        payload = {"valuation_rate": float(rate)}
        return await self._request("PUT", f"/api/resource/Item/{encoded_item}", json_body=payload)

    def describe_write_action(
        self, action_type: str, params: Dict[str, Any]
    ) -> Dict[str, Any]:
        if action_type == "update_credit_limit":
            customer = quote(str(params.get("customer", "")), safe="")
            return {
                "method": "PUT",
                "endpoint": f"/api/resource/Customer/{customer}",
                "payload": {"credit_limit": params.get("new_limit")},
            }
        if action_type == "create_material_request":
            return {
                "method": "POST",
                "endpoint": "/api/resource/Material Request",
                "payload": {
                    "doctype": "Material Request",
                    "material_request_type": "Material Transfer",
                    "items": [
                        {
                            "item_code": params.get("item"),
                            "qty": params.get("qty"),
                            "warehouse": params.get("warehouse"),
                        }
                    ],
                },
            }
        if action_type == "add_user_role":
            user = quote(str(params.get("user", "")), safe="")
            return {
                "method": "PUT",
                "endpoint": f"/api/resource/User/{user}",
                "payload": {"append_role": params.get("role")},
            }
        if action_type == "update_frozen_date":
            return {
                "method": "PUT",
                "endpoint": "/api/resource/Accounts Settings/Accounts Settings",
                "payload": {"acc_frozen_upto": params.get("date")},
            }
        if action_type == "set_valuation_rate":
            item = quote(str(params.get("item", "")), safe="")
            return {
                "method": "PUT",
                "endpoint": f"/api/resource/Item/{item}",
                "payload": {"valuation_rate": params.get("rate")},
            }
        return {"method": "UNKNOWN", "endpoint": "", "payload": params}
