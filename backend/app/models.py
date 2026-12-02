"""SQLAlchemy ORM models matching Section 13 of the PRD."""

from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Ticket(Base):
    __tablename__ = "tickets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    reporter: Mapped[str] = mapped_column(String(120), nullable=False)
    erp_document_id: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)

    category: Mapped[Optional[str]] = mapped_column(String(80), nullable=True, index=True)
    priority: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    status: Mapped[str] = mapped_column(String(40), default="New", nullable=False, index=True)
    confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    entities_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    root_cause: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    evidence_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    user_reply_draft: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    escalation_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    trace_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    runs: Mapped[List["AgentRun"]] = relationship(
        "AgentRun", back_populates="ticket", cascade="all, delete-orphan", order_by="AgentRun.started_at"
    )
    proposals: Mapped[List["Proposal"]] = relationship(
        "Proposal", back_populates="ticket", cascade="all, delete-orphan", order_by="Proposal.id"
    )
    feedbacks: Mapped[List["Feedback"]] = relationship(
        "Feedback", back_populates="ticket", cascade="all, delete-orphan", order_by="Feedback.id"
    )


class AgentRun(Base):
    __tablename__ = "agent_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    ticket_id: Mapped[int] = mapped_column(ForeignKey("tickets.id"), nullable=False, index=True)
    stage: Mapped[str] = mapped_column(String(40), default="investigation", nullable=False)
    model: Mapped[str] = mapped_column(String(80), nullable=False)
    tokens_in: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tokens_out: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    outcome: Mapped[str] = mapped_column(String(40), default="running", nullable=False)

    ticket: Mapped["Ticket"] = relationship("Ticket", back_populates="runs")
    steps: Mapped[List["Step"]] = relationship(
        "Step", back_populates="run", cascade="all, delete-orphan", order_by="Step.timestamp, Step.id"
    )


class Step(Base):
    __tablename__ = "steps"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("agent_runs.id"), nullable=False, index=True)
    type: Mapped[str] = mapped_column(String(40), nullable=False)  # tool_call, tool_result, model_message
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    input_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    output_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    run: Mapped["AgentRun"] = relationship("AgentRun", back_populates="steps")


class Proposal(Base):
    __tablename__ = "proposals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    ticket_id: Mapped[int] = mapped_column(ForeignKey("tickets.id"), nullable=False, index=True)
    action_type: Mapped[str] = mapped_column(String(80), nullable=False)
    params_json: Mapped[str] = mapped_column(Text, nullable=False)
    api_preview_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(30), default="pending", nullable=False
    )  # pending, approved, rejected, executed, failed
    decided_by: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    execution_result_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    ticket: Mapped["Ticket"] = relationship("Ticket", back_populates="proposals")


class Feedback(Base):
    __tablename__ = "feedback"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    ticket_id: Mapped[int] = mapped_column(ForeignKey("tickets.id"), nullable=False, index=True)
    rating: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    edited_reply: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    ticket: Mapped["Ticket"] = relationship("Ticket", back_populates="feedbacks")


class EvalResult(Base):
    __tablename__ = "eval_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    eval_run_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    case_id: Mapped[str] = mapped_column(String(64), nullable=False)
    ticket_title: Mapped[str] = mapped_column(String(255), nullable=False)
    ticket_text: Mapped[str] = mapped_column(Text, nullable=False)
    expected_category: Mapped[str] = mapped_column(String(80), nullable=False)
    expected_root_cause: Mapped[str] = mapped_column(Text, nullable=False)
    expected_action: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    expected_escalated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    actual_category: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    actual_root_cause: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    actual_action: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    actual_escalated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    actual_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    category_match: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    root_cause_match: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    action_match: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    escalation_match: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    failure_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    tool_calls_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    latency_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    tokens_in: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tokens_out: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estimated_cost_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
