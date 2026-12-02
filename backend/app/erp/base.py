"""Swappable ERP connector abstraction (ERPNext, future SAP OData/RFC, etc.)."""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional


class ERPConnectorError(Exception):
    """Raised when an ERP API call fails after retries or returns an error."""

    def __init__(self, message: str, status_code: Optional[int] = None, detail: Any = None):
        super().__init__(message)
        self.status_code = status_code
        self.detail = detail


class ERPPermissionError(ERPConnectorError):
    """Raised when the configured ERP credential lacks permission for the action."""


class ERPConnector(ABC):
    """Abstract interface for ERP systems (ERPNext today, SAP OData/BAPI later).

    Read methods are exposed to the investigation agent through ReadOnlyERPFacade.
    Write methods are ONLY invoked by ApprovalExecutor using a separate write credential.
    """

    # --- Read operations (safe for investigation agent) ---

    @abstractmethod
    async def get_document(self, doctype: str, name: str) -> Dict[str, Any]:
        """Fetch a single ERP document by DocType and document name/ID."""

    @abstractmethod
    async def list_documents(
        self,
        doctype: str,
        filters: Optional[Dict[str, Any]] = None,
        fields: Optional[List[str]] = None,
        limit: int = 20,
    ) -> List[Dict[str, Any]]:
        """Search/list documents matching optional filters."""

    @abstractmethod
    async def get_stock_balance(
        self, item_code: str, warehouse: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Get current Bin stock quantities for an item (optionally filtered by warehouse)."""

    @abstractmethod
    async def get_customer_credit_status(self, customer: str) -> Dict[str, Any]:
        """Return customer credit limit, outstanding invoices, and utilization."""

    @abstractmethod
    async def get_user_roles(self, user: str) -> Dict[str, Any]:
        """Return user status (enabled/disabled) and assigned ERP roles."""

    @abstractmethod
    async def get_role_permissions(self, doctype: str) -> List[Dict[str, Any]]:
        """Return role permission matrix (read/write/submit/create) for a DocType."""

    @abstractmethod
    async def get_accounts_settings(self) -> Dict[str, Any]:
        """Return global Accounts Settings and current Fiscal Year information."""

    @abstractmethod
    async def get_stock_ledger(
        self, item_code: str, limit: int = 20
    ) -> List[Dict[str, Any]]:
        """Return recent Stock Ledger Entries for an item."""

    # --- Write operations (ONLY callable via ApprovalExecutor) ---

    @abstractmethod
    async def update_credit_limit(self, customer: str, new_limit: float) -> Dict[str, Any]:
        """Update a customer's credit limit."""

    @abstractmethod
    async def create_material_request(
        self, item: str, qty: float, warehouse: str
    ) -> Dict[str, Any]:
        """Create a Material Request for stock replenishment or transfer."""

    @abstractmethod
    async def add_user_role(self, user: str, role: str) -> Dict[str, Any]:
        """Grant a role to an ERP user."""

    @abstractmethod
    async def update_frozen_date(self, date: str) -> Dict[str, Any]:
        """Update Accounts Settings acc_frozen_upto date (YYYY-MM-DD)."""

    @abstractmethod
    async def set_valuation_rate(self, item: str, rate: float) -> Dict[str, Any]:
        """Set an item's valuation rate."""

    @abstractmethod
    def describe_write_action(
        self, action_type: str, params: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Return exact HTTP method, endpoint, and payload preview for human approval."""


class ReadOnlyERPFacade:
    """Structural safety boundary: exposes ONLY whitelisted read methods to the agent.

    Even if prompted or injected, the agent object has no reference to write methods.
    """

    def __init__(self, connector: ERPConnector):
        self._connector = connector

    async def get_document(self, doctype: str, name: str) -> Dict[str, Any]:
        return await self._connector.get_document(doctype, name)

    async def search_documents(
        self,
        doctype: str,
        filters: Optional[Dict[str, Any]] = None,
        fields: Optional[List[str]] = None,
        limit: int = 20,
    ) -> List[Dict[str, Any]]:
        return await self._connector.list_documents(
            doctype=doctype, filters=filters, fields=fields, limit=limit
        )

    async def get_stock_balance(
        self, item_code: str, warehouse: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        return await self._connector.get_stock_balance(item_code=item_code, warehouse=warehouse)

    async def get_customer_credit_status(self, customer: str) -> Dict[str, Any]:
        return await self._connector.get_customer_credit_status(customer=customer)

    async def get_user_roles(self, user: str) -> Dict[str, Any]:
        return await self._connector.get_user_roles(user=user)

    async def get_role_permissions(self, doctype: str) -> List[Dict[str, Any]]:
        return await self._connector.get_role_permissions(doctype=doctype)

    async def get_accounts_settings(self) -> Dict[str, Any]:
        return await self._connector.get_accounts_settings()

    async def get_stock_ledger(
        self, item_code: str, limit: int = 20
    ) -> List[Dict[str, Any]]:
        return await self._connector.get_stock_ledger(item_code=item_code, limit=limit)
