"""Whitelisted read-only ERP tools, argument schemas, and Anthropic tool definitions."""

import json
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, ValidationError

from app.erp.base import ERPConnectorError, ReadOnlyERPFacade

WHITELISTED_READ_TOOLS = {
    "get_document",
    "search_documents",
    "get_stock_balance",
    "get_customer_credit_status",
    "get_user_roles",
    "get_role_permissions",
    "get_accounts_settings",
    "get_stock_ledger",
}


class GetDocumentArgs(BaseModel):
    doctype: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=120)


class SearchDocumentsArgs(BaseModel):
    doctype: str = Field(min_length=1, max_length=100)
    filters: Optional[Dict[str, Any]] = None
    fields: Optional[List[str]] = None
    limit: int = Field(default=20, ge=1, le=50)


class GetStockBalanceArgs(BaseModel):
    item_code: str = Field(min_length=1, max_length=120)
    warehouse: Optional[str] = Field(default=None, max_length=120)


class GetCustomerCreditStatusArgs(BaseModel):
    customer: str = Field(min_length=1, max_length=120)


class GetUserRolesArgs(BaseModel):
    user: str = Field(min_length=1, max_length=120)


class GetRolePermissionsArgs(BaseModel):
    doctype: str = Field(min_length=1, max_length=100)


class GetAccountsSettingsArgs(BaseModel):
    pass


class GetStockLedgerArgs(BaseModel):
    item_code: str = Field(min_length=1, max_length=120)
    limit: int = Field(default=20, ge=1, le=50)


TOOL_ARG_VALIDATORS = {
    "get_document": GetDocumentArgs,
    "search_documents": SearchDocumentsArgs,
    "get_stock_balance": GetStockBalanceArgs,
    "get_customer_credit_status": GetCustomerCreditStatusArgs,
    "get_user_roles": GetUserRolesArgs,
    "get_role_permissions": GetRolePermissionsArgs,
    "get_accounts_settings": GetAccountsSettingsArgs,
    "get_stock_ledger": GetStockLedgerArgs,
}


def get_anthropic_tools() -> List[Dict[str, Any]]:
    """Return Anthropic Messages API tool schemas for read-only tools + submit_diagnosis."""
    return [
        {
            "name": "get_document",
            "description": "Read a single ERP document by DocType and document ID/name.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "doctype": {"type": "string", "description": "ERPNext DocType, e.g. 'Sales Invoice', 'Sales Order', 'Item', 'Journal Entry'"},
                    "name": {"type": "string", "description": "Document ID/name, e.g. 'SINV-0007', 'SO-0012', 'ITM-100'"},
                },
                "required": ["doctype", "name"],
            },
        },
        {
            "name": "search_documents",
            "description": "Search ERP documents by DocType and optional equality filters.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "doctype": {"type": "string"},
                    "filters": {"type": "object", "additionalProperties": True},
                    "fields": {"type": "array", "items": {"type": "string"}},
                    "limit": {"type": "integer", "minimum": 1, "maximum": 50, "default": 20},
                },
                "required": ["doctype"],
            },
        },
        {
            "name": "get_stock_balance",
            "description": "Check Bin stock quantities for an item across all warehouses or a specific warehouse.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "item_code": {"type": "string"},
                    "warehouse": {"type": "string"},
                },
                "required": ["item_code"],
            },
        },
        {
            "name": "get_customer_credit_status",
            "description": "Get customer credit limit, outstanding invoices, and available credit.",
            "input_schema": {
                "type": "object",
                "properties": {"customer": {"type": "string"}},
                "required": ["customer"],
            },
        },
        {
            "name": "get_user_roles",
            "description": "Get an ERP user's enabled status and assigned roles.",
            "input_schema": {
                "type": "object",
                "properties": {"user": {"type": "string"}},
                "required": ["user"],
            },
        },
        {
            "name": "get_role_permissions",
            "description": "Get role permission matrix (read, write, create, submit) for a DocType.",
            "input_schema": {
                "type": "object",
                "properties": {"doctype": {"type": "string"}},
                "required": ["doctype"],
            },
        },
        {
            "name": "get_accounts_settings",
            "description": "Get Accounts Settings (including acc_frozen_upto) and active Fiscal Years.",
            "input_schema": {"type": "object", "properties": {}},
        },
        {
            "name": "get_stock_ledger",
            "description": "Get recent Stock Ledger Entries for an item.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "item_code": {"type": "string"},
                    "limit": {"type": "integer", "minimum": 1, "maximum": 50, "default": 20},
                },
                "required": ["item_code"],
            },
        },
        {
            "name": "submit_diagnosis",
            "description": "Submit the final structured investigation diagnosis once sufficient evidence is gathered or escalation is required.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "root_cause": {"type": "string", "description": "Clear explanation of the root cause, or why the issue cannot be diagnosed safely."},
                    "evidence": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "tool": {"type": "string"},
                                "summary": {"type": "string"},
                                "data": {"type": "object", "additionalProperties": True},
                            },
                            "required": ["tool", "summary"],
                        },
                    },
                    "confidence": {"type": "number", "minimum": 0.0, "maximum": 1.0},
                    "proposed_action": {
                        "type": ["object", "null"],
                        "properties": {
                            "action_type": {
                                "type": "string",
                                "enum": [
                                    "update_credit_limit",
                                    "create_material_request",
                                    "add_user_role",
                                    "update_frozen_date",
                                    "set_valuation_rate",
                                ],
                            },
                            "params": {"type": "object", "additionalProperties": True},
                            "explanation": {"type": "string"},
                        },
                        "required": ["action_type", "params", "explanation"],
                    },
                    "user_reply_draft": {"type": "string"},
                    "escalation_reason": {"type": ["string", "null"]},
                },
                "required": ["root_cause", "evidence", "confidence", "user_reply_draft"],
            },
        },
    ]


class ToolExecutionError(Exception):
    """Raised when a tool call violates whitelist or schema validation."""


class ReadOnlyToolExecutor:
    """Executes ONLY whitelisted read-only tools against ReadOnlyERPFacade."""

    def __init__(self, erp: ReadOnlyERPFacade):
        self.erp = erp

    async def execute(self, tool_name: str, raw_args: Dict[str, Any]) -> Dict[str, Any]:
        if tool_name not in WHITELISTED_READ_TOOLS:
            raise ToolExecutionError(f"Tool '{tool_name}' is not in the read-only whitelist")

        validator_cls = TOOL_ARG_VALIDATORS[tool_name]
        try:
            validated = validator_cls(**(raw_args or {}))
        except ValidationError as exc:
            raise ToolExecutionError(f"Invalid arguments for {tool_name}: {exc}") from exc

        try:
            if tool_name == "get_document":
                result = await self.erp.get_document(validated.doctype, validated.name)
            elif tool_name == "search_documents":
                result = await self.erp.search_documents(
                    doctype=validated.doctype,
                    filters=validated.filters,
                    fields=validated.fields,
                    limit=validated.limit,
                )
            elif tool_name == "get_stock_balance":
                result = await self.erp.get_stock_balance(
                    item_code=validated.item_code, warehouse=validated.warehouse
                )
            elif tool_name == "get_customer_credit_status":
                result = await self.erp.get_customer_credit_status(customer=validated.customer)
            elif tool_name == "get_user_roles":
                result = await self.erp.get_user_roles(user=validated.user)
            elif tool_name == "get_role_permissions":
                result = await self.erp.get_role_permissions(doctype=validated.doctype)
            elif tool_name == "get_accounts_settings":
                result = await self.erp.get_accounts_settings()
            elif tool_name == "get_stock_ledger":
                result = await self.erp.get_stock_ledger(
                    item_code=validated.item_code, limit=validated.limit
                )
            else:
                raise ToolExecutionError(f"Unsupported tool: {tool_name}")

            return {"ok": True, "result": result}
        except ERPConnectorError as exc:
            return {
                "ok": False,
                "error": str(exc),
                "status_code": exc.status_code,
            }
        except Exception as exc:  # pragma: no cover - defensive fallback
            return {"ok": False, "error": f"Unexpected tool failure: {exc}"}

    @staticmethod
    def serialize_result(payload: Dict[str, Any]) -> str:
        return json.dumps(payload, default=str)
