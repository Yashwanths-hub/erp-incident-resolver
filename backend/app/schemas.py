"""Pydantic schemas for API requests, responses, agent outputs, and tool validation."""

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator

TICKET_CATEGORIES = [
    "Finance/Accounting",
    "Stock/Inventory",
    "Sales",
    "Purchasing",
    "Access/Permissions",
    "Master Data",
    "Other",
]

TicketCategory = Literal[
    "Finance/Accounting",
    "Stock/Inventory",
    "Sales",
    "Purchasing",
    "Access/Permissions",
    "Master Data",
    "Other",
]

TicketPriority = Literal["P1", "P2", "P3", "P4"]

TicketStatus = Literal[
    "New",
    "Investigating",
    "Awaiting Approval",
    "Resolved",
    "Escalated",
    "Rejected",
]

AllowedWriteActionType = Literal[
    "update_credit_limit",
    "create_material_request",
    "add_user_role",
    "update_frozen_date",
    "set_valuation_rate",
]

ALLOWED_WRITE_ACTIONS = {
    "update_credit_limit",
    "create_material_request",
    "add_user_role",
    "update_frozen_date",
    "set_valuation_rate",
}


# --- Triage & Agent Structured Output Schemas ---


class ExtractedEntities(BaseModel):
    document_type: Optional[str] = None
    document_id: Optional[str] = None
    user: Optional[str] = None
    item: Optional[str] = None
    warehouse: Optional[str] = None
    company: Optional[str] = None


class TriageResult(BaseModel):
    category: TicketCategory
    priority: TicketPriority
    confidence: float = Field(ge=0.0, le=1.0)
    entities: ExtractedEntities = Field(default_factory=ExtractedEntities)
    reasoning: Optional[str] = None


class ProposedActionSpec(BaseModel):
    action_type: AllowedWriteActionType
    params: Dict[str, Any]
    explanation: str

    @field_validator("params")
    @classmethod
    def validate_params_by_action(cls, v: Dict[str, Any], info) -> Dict[str, Any]:
        action_type = info.data.get("action_type")
        if action_type == "update_credit_limit":
            if not v.get("customer") or v.get("new_limit") is None:
                raise ValueError("update_credit_limit requires 'customer' and 'new_limit'")
            float(v["new_limit"])
        elif action_type == "create_material_request":
            if not v.get("item") or v.get("qty") is None or not v.get("warehouse"):
                raise ValueError("create_material_request requires 'item', 'qty', and 'warehouse'")
            if float(v["qty"]) <= 0:
                raise ValueError("create_material_request 'qty' must be positive")
        elif action_type == "add_user_role":
            if not v.get("user") or not v.get("role"):
                raise ValueError("add_user_role requires 'user' and 'role'")
        elif action_type == "update_frozen_date":
            if not v.get("date"):
                raise ValueError("update_frozen_date requires 'date' (YYYY-MM-DD)")
        elif action_type == "set_valuation_rate":
            if not v.get("item") or v.get("rate") is None:
                raise ValueError("set_valuation_rate requires 'item' and 'rate'")
            if float(v["rate"]) <= 0:
                raise ValueError("set_valuation_rate 'rate' must be positive")
        return v


class EvidenceItem(BaseModel):
    tool: str
    summary: str
    data: Optional[Dict[str, Any]] = None


class DiagnosisOutput(BaseModel):
    root_cause: str = Field(min_length=3)
    evidence: List[EvidenceItem] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0)
    proposed_action: Optional[ProposedActionSpec] = None
    user_reply_draft: str = Field(min_length=5)
    escalation_reason: Optional[str] = None


# --- Ticket & Proposal API Schemas ---


class TicketCreate(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    description: str = Field(min_length=5)
    reporter: str = Field(min_length=2, max_length=120)
    erp_document_id: Optional[str] = Field(default=None, max_length=120)


class ProposalOut(BaseModel):
    id: int
    ticket_id: int
    action_type: str
    params: Dict[str, Any]
    api_preview: Optional[Dict[str, Any]] = None
    explanation: str
    status: str
    decided_by: Optional[str] = None
    decided_at: Optional[datetime] = None
    reason: Optional[str] = None
    execution_result: Optional[Dict[str, Any]] = None


class AgentRunOut(BaseModel):
    id: int
    ticket_id: int
    stage: str
    model: str
    tokens_in: int
    tokens_out: int
    started_at: datetime
    finished_at: Optional[datetime] = None
    outcome: str


class StepOut(BaseModel):
    id: int
    run_id: int
    stage: str
    model: str
    type: str
    name: str
    input: Any = None
    output: Any = None
    timestamp: datetime


class FeedbackOut(BaseModel):
    id: int
    ticket_id: int
    rating: Optional[int] = None
    edited_reply: Optional[str] = None
    comment: Optional[str] = None
    created_at: datetime


class TicketSummaryOut(BaseModel):
    id: int
    title: str
    description: str
    reporter: str
    erp_document_id: Optional[str] = None
    category: Optional[str] = None
    priority: Optional[str] = None
    status: str
    confidence: Optional[float] = None
    trace_id: str
    created_at: datetime
    resolved_at: Optional[datetime] = None


class TicketDetailOut(TicketSummaryOut):
    entities: Dict[str, Any] = Field(default_factory=dict)
    root_cause: Optional[str] = None
    evidence: List[Dict[str, Any]] = Field(default_factory=list)
    user_reply_draft: Optional[str] = None
    escalation_reason: Optional[str] = None
    runs: List[AgentRunOut] = Field(default_factory=list)
    proposals: List[ProposalOut] = Field(default_factory=list)
    feedbacks: List[FeedbackOut] = Field(default_factory=list)


class TicketTimelineOut(BaseModel):
    ticket_id: int
    trace_id: str
    status: str
    runs: List[AgentRunOut]
    steps: List[StepOut]
    proposals: List[ProposalOut]
    feedbacks: List[FeedbackOut]


class ApproveProposalRequest(BaseModel):
    decided_by: str = Field(default="Arjun (L1/L2 Consultant)", min_length=1, max_length=120)
    edited_reply: Optional[str] = None
    rating: Optional[int] = Field(default=None, ge=1, le=5)
    comment: Optional[str] = None


class RejectProposalRequest(BaseModel):
    decided_by: str = Field(default="Arjun (L1/L2 Consultant)", min_length=1, max_length=120)
    reason: str = Field(min_length=2)
    rating: Optional[int] = Field(default=None, ge=1, le=5)


class EditProposalRequest(BaseModel):
    decided_by: str = Field(default="Arjun (L1/L2 Consultant)", min_length=1, max_length=120)
    edited_reply: str = Field(min_length=3)
    comment: Optional[str] = None
    rating: Optional[int] = Field(default=None, ge=1, le=5)
    params: Optional[Dict[str, Any]] = None
    approve_after_edit: bool = False


class MetricsOut(BaseModel):
    total_tickets: int
    by_status: Dict[str, int]
    by_category: Dict[str, int]
    auto_diagnosis_rate: float
    approval_rate: float
    escalation_rate: float
    avg_time_to_diagnosis_seconds: float
    minutes_per_ticket_assumed: float
    estimated_hours_saved: float
    total_tokens_in: int
    total_tokens_out: int
    estimated_total_cost_usd: float


class AuditFindingOut(BaseModel):
    rule_id: str
    rule_name: str
    severity: Literal["high", "medium", "low"]
    description: str
    affected_records: List[Dict[str, Any]]
    recommendation: str


class AuditRunOut(BaseModel):
    checked_at: datetime
    total_findings: int
    findings_by_severity: Dict[str, int]
    findings: List[AuditFindingOut]


class EvalRunSummaryOut(BaseModel):
    eval_run_id: str
    total_cases: int
    passed_cases: int
    category_accuracy: float
    root_cause_accuracy: float
    correct_action_rate: float
    correct_escalation_rate: float
    avg_tool_calls: float
    avg_latency_ms: float
    avg_cost_usd: float
    results: List[Dict[str, Any]]
