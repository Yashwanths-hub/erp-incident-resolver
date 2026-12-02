"""FastAPI backend entrypoint for ERP Incident Resolver (Mini Dodge AI)."""

import json
import uuid
from contextlib import asynccontextmanager
from typing import Any, Dict, List, Optional

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from app.agent.investigator import investigate_ticket
from app.agent.triage import run_triage
from app.auditor import run_config_audit
from app.config import Settings, get_settings
from app.db import get_db, init_db
from app.erp.base import ERPConnector
from app.erp.erpnext import ERPNextConnector
from app.eval_runner import run_evaluation
from app.executor import ApprovalExecutionError, ApprovalExecutor
from app.logging_config import get_logger, trace_id_var
from app.metrics import compute_metrics
from app.models import EvalResult, Proposal, Ticket
from app.schemas import (
    AgentRunOut,
    ApproveProposalRequest,
    AuditRunOut,
    EditProposalRequest,
    EvalRunSummaryOut,
    FeedbackOut,
    MetricsOut,
    ProposalOut,
    RejectProposalRequest,
    StepOut,
    TicketCreate,
    TicketDetailOut,
    TicketSummaryOut,
    TicketTimelineOut,
)

logger = get_logger(__name__)


def build_read_connector(settings: Settings) -> ERPConnector:
    """Create the read-only ERP connector for the investigation agent."""
    return ERPNextConnector(
        base_url=settings.erp_base_url,
        api_key=settings.erp_read_api_key,
        api_secret=settings.erp_read_api_secret,
        timeout_seconds=settings.erp_timeout_seconds,
    )


def build_write_connector(settings: Settings) -> ERPConnector:
    """Create the limited write ERP connector used ONLY by ApprovalExecutor."""
    return ERPNextConnector(
        base_url=settings.erp_base_url,
        api_key=settings.erp_write_api_key,
        api_secret=settings.erp_write_api_secret,
        timeout_seconds=settings.erp_timeout_seconds,
    )


def _safe_json_load(raw: Optional[str], default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return default


def _proposal_to_out(p: Proposal) -> ProposalOut:
    return ProposalOut(
        id=p.id,
        ticket_id=p.ticket_id,
        action_type=p.action_type,
        params=_safe_json_load(p.params_json, {}),
        api_preview=_safe_json_load(p.api_preview_json, None),
        explanation=p.explanation,
        status=p.status,
        decided_by=p.decided_by,
        decided_at=p.decided_at,
        reason=p.reason,
        execution_result=_safe_json_load(p.execution_result_json, None),
    )


def _ticket_to_summary(t: Ticket) -> TicketSummaryOut:
    return TicketSummaryOut(
        id=t.id,
        title=t.title,
        description=t.description,
        reporter=t.reporter,
        erp_document_id=t.erp_document_id,
        category=t.category,
        priority=t.priority,
        status=t.status,
        confidence=t.confidence,
        trace_id=t.trace_id,
        created_at=t.created_at,
        resolved_at=t.resolved_at,
    )


def _ticket_to_detail(t: Ticket) -> TicketDetailOut:
    return TicketDetailOut(
        id=t.id,
        title=t.title,
        description=t.description,
        reporter=t.reporter,
        erp_document_id=t.erp_document_id,
        category=t.category,
        priority=t.priority,
        status=t.status,
        confidence=t.confidence,
        trace_id=t.trace_id,
        created_at=t.created_at,
        resolved_at=t.resolved_at,
        entities=_safe_json_load(t.entities_json, {}),
        root_cause=t.root_cause,
        evidence=_safe_json_load(t.evidence_json, []),
        user_reply_draft=t.user_reply_draft,
        escalation_reason=t.escalation_reason,
        runs=[
            AgentRunOut(
                id=r.id,
                ticket_id=r.ticket_id,
                stage=r.stage,
                model=r.model,
                tokens_in=r.tokens_in,
                tokens_out=r.tokens_out,
                started_at=r.started_at,
                finished_at=r.finished_at,
                outcome=r.outcome,
            )
            for r in t.runs
        ],
        proposals=[_proposal_to_out(p) for p in t.proposals],
        feedbacks=[
            FeedbackOut(
                id=f.id,
                ticket_id=f.ticket_id,
                rating=f.rating,
                edited_reply=f.edited_reply,
                comment=f.comment,
                created_at=f.created_at,
            )
            for f in t.feedbacks
        ],
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


def create_app(
    read_connector_override: Optional[ERPConnector] = None,
    write_connector_override: Optional[ERPConnector] = None,
) -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, version="1.0.0", lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    def get_read_connector() -> ERPConnector:
        return read_connector_override or build_read_connector(get_settings())

    def get_write_connector() -> ERPConnector:
        return write_connector_override or build_write_connector(get_settings())

    @app.get("/health")
    async def health() -> Dict[str, Any]:
        cfg = get_settings()
        return {
            "status": "ok",
            "llm_mode": cfg.effective_llm_mode,
            "agent_model": cfg.agent_model,
            "triage_model": cfg.triage_model,
            "erp_base_url": cfg.erp_base_url,
        }

    @app.post("/tickets", response_model=TicketDetailOut, status_code=201)
    async def create_ticket(
        payload: TicketCreate,
        db: Session = Depends(get_db),
    ) -> TicketDetailOut:
        cfg = get_settings()
        trace_id = f"trc-{uuid.uuid4().hex[:12]}"
        token = trace_id_var.set(trace_id)
        try:
            ticket = Ticket(
                title=payload.title,
                description=payload.description,
                reporter=payload.reporter,
                erp_document_id=payload.erp_document_id,
                status="New",
                trace_id=trace_id,
            )
            db.add(ticket)
            db.commit()
            db.refresh(ticket)

            logger.info("Ticket created", extra={"extra_data": {"ticket_id": ticket.id}})
            ticket.status = "Investigating"
            db.flush()

            triage = await run_triage(db, ticket, cfg)
            ticket.category = triage.category
            ticket.priority = triage.priority
            ticket.entities_json = triage.entities.model_dump_json()
            db.flush()

            read_conn = get_read_connector()
            write_conn = get_write_connector()
            await investigate_ticket(
                db=db,
                ticket=ticket,
                triage=triage,
                read_connector=read_conn,
                write_connector_preview=write_conn,
                settings=cfg,
            )
            db.commit()
            db.refresh(ticket)
            logger.info(
                "Ticket investigation completed",
                extra={"extra_data": {"ticket_id": ticket.id, "status": ticket.status}},
            )
            return _ticket_to_detail(ticket)
        finally:
            trace_id_var.reset(token)

    @app.get("/tickets", response_model=List[TicketSummaryOut])
    async def list_tickets(
        status: Optional[str] = Query(default=None),
        category: Optional[str] = Query(default=None),
        db: Session = Depends(get_db),
    ) -> List[TicketSummaryOut]:
        query = db.query(Ticket)
        if status:
            query = query.filter(Ticket.status == status)
        if category:
            query = query.filter(Ticket.category == category)
        rows = query.order_by(Ticket.created_at.desc(), Ticket.id.desc()).all()
        return [_ticket_to_summary(t) for t in rows]

    @app.get("/tickets/{ticket_id}", response_model=TicketDetailOut)
    async def get_ticket(ticket_id: int, db: Session = Depends(get_db)) -> TicketDetailOut:
        ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
        if not ticket:
            raise HTTPException(status_code=404, detail=f"Ticket {ticket_id} not found")
        return _ticket_to_detail(ticket)

    @app.get("/tickets/{ticket_id}/timeline", response_model=TicketTimelineOut)
    async def get_ticket_timeline(
        ticket_id: int, db: Session = Depends(get_db)
    ) -> TicketTimelineOut:
        ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
        if not ticket:
            raise HTTPException(status_code=404, detail=f"Ticket {ticket_id} not found")

        steps: List[StepOut] = []
        for run in ticket.runs:
            for s in run.steps:
                steps.append(
                    StepOut(
                        id=s.id,
                        run_id=s.run_id,
                        stage=run.stage,
                        model=run.model,
                        type=s.type,
                        name=s.name,
                        input=_safe_json_load(s.input_json, s.input_json),
                        output=_safe_json_load(s.output_json, s.output_json),
                        timestamp=s.timestamp,
                    )
                )
        steps.sort(key=lambda item: (item.timestamp, item.id))

        return TicketTimelineOut(
            ticket_id=ticket.id,
            trace_id=ticket.trace_id,
            status=ticket.status,
            runs=[
                AgentRunOut(
                    id=r.id,
                    ticket_id=r.ticket_id,
                    stage=r.stage,
                    model=r.model,
                    tokens_in=r.tokens_in,
                    tokens_out=r.tokens_out,
                    started_at=r.started_at,
                    finished_at=r.finished_at,
                    outcome=r.outcome,
                )
                for r in ticket.runs
            ],
            steps=steps,
            proposals=[_proposal_to_out(p) for p in ticket.proposals],
            feedbacks=[
                FeedbackOut(
                    id=f.id,
                    ticket_id=f.ticket_id,
                    rating=f.rating,
                    edited_reply=f.edited_reply,
                    comment=f.comment,
                    created_at=f.created_at,
                )
                for f in ticket.feedbacks
            ],
        )

    @app.post("/proposals/{proposal_id}/approve", response_model=ProposalOut)
    async def approve_proposal(
        proposal_id: int,
        payload: ApproveProposalRequest,
        db: Session = Depends(get_db),
    ) -> ProposalOut:
        proposal = db.query(Proposal).filter(Proposal.id == proposal_id).first()
        if not proposal:
            raise HTTPException(status_code=404, detail=f"Proposal {proposal_id} not found")

        executor = ApprovalExecutor(get_write_connector())
        try:
            updated = await executor.approve_and_execute(
                db=db,
                proposal=proposal,
                decided_by=payload.decided_by,
                edited_reply=payload.edited_reply,
                rating=payload.rating,
                comment=payload.comment,
            )
            db.commit()
            db.refresh(updated)
            return _proposal_to_out(updated)
        except ApprovalExecutionError as exc:
            db.rollback()
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/proposals/{proposal_id}/reject", response_model=ProposalOut)
    async def reject_proposal(
        proposal_id: int,
        payload: RejectProposalRequest,
        db: Session = Depends(get_db),
    ) -> ProposalOut:
        proposal = db.query(Proposal).filter(Proposal.id == proposal_id).first()
        if not proposal:
            raise HTTPException(status_code=404, detail=f"Proposal {proposal_id} not found")

        executor = ApprovalExecutor(get_write_connector())
        try:
            updated = executor.reject(
                db=db,
                proposal=proposal,
                decided_by=payload.decided_by,
                reason=payload.reason,
                rating=payload.rating,
            )
            db.commit()
            db.refresh(updated)
            return _proposal_to_out(updated)
        except ApprovalExecutionError as exc:
            db.rollback()
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/proposals/{proposal_id}/edit", response_model=ProposalOut)
    async def edit_proposal(
        proposal_id: int,
        payload: EditProposalRequest,
        db: Session = Depends(get_db),
    ) -> ProposalOut:
        proposal = db.query(Proposal).filter(Proposal.id == proposal_id).first()
        if not proposal:
            raise HTTPException(status_code=404, detail=f"Proposal {proposal_id} not found")

        executor = ApprovalExecutor(get_write_connector())
        try:
            updated = await executor.edit(
                db=db,
                proposal=proposal,
                decided_by=payload.decided_by,
                edited_reply=payload.edited_reply,
                comment=payload.comment,
                rating=payload.rating,
                params=payload.params,
                approve_after_edit=payload.approve_after_edit,
            )
            db.commit()
            db.refresh(updated)
            return _proposal_to_out(updated)
        except (ApprovalExecutionError, ValueError) as exc:
            db.rollback()
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/metrics", response_model=MetricsOut)
    async def get_metrics(
        minutes_per_ticket: float = Query(default=25.0, ge=1.0, le=240.0),
        db: Session = Depends(get_db),
    ) -> MetricsOut:
        return compute_metrics(db, minutes_per_ticket=minutes_per_ticket)

    @app.post("/eval/run", response_model=EvalRunSummaryOut)
    async def trigger_eval(db: Session = Depends(get_db)) -> EvalRunSummaryOut:
        cfg = get_settings()
        return await run_evaluation(
            db=db,
            settings=cfg,
            use_isolated_mock_erp=True,
        )

    @app.get("/eval/results", response_model=Optional[EvalRunSummaryOut])
    async def get_latest_eval_results(db: Session = Depends(get_db)) -> Optional[EvalRunSummaryOut]:
        latest = db.query(EvalResult).order_by(EvalResult.created_at.desc(), EvalResult.id.desc()).first()
        if not latest:
            return None
        rows = (
            db.query(EvalResult)
            .filter(EvalResult.eval_run_id == latest.eval_run_id)
            .order_by(EvalResult.id.asc())
            .all()
        )
        total = len(rows) or 1
        esc_rows = [r for r in rows if r.expected_escalated]
        return EvalRunSummaryOut(
            eval_run_id=latest.eval_run_id,
            total_cases=len(rows),
            passed_cases=sum(1 for r in rows if r.passed),
            category_accuracy=round(sum(1 for r in rows if r.category_match) / total, 3),
            root_cause_accuracy=round(sum(1 for r in rows if r.root_cause_match) / total, 3),
            correct_action_rate=round(sum(1 for r in rows if r.action_match) / total, 3),
            correct_escalation_rate=round(
                (sum(1 for r in esc_rows if r.escalation_match) / len(esc_rows))
                if esc_rows
                else 1.0,
                3,
            ),
            avg_tool_calls=round(sum(r.tool_calls_count for r in rows) / total, 2),
            avg_latency_ms=round(sum(r.latency_ms for r in rows) / total, 2),
            avg_cost_usd=round(sum(r.estimated_cost_usd for r in rows) / total, 6),
            results=[
                {
                    "case_id": r.case_id,
                    "title": r.ticket_title,
                    "expected_category": r.expected_category,
                    "actual_category": r.actual_category,
                    "expected_action": r.expected_action,
                    "actual_action": r.actual_action,
                    "expected_escalated": r.expected_escalated,
                    "actual_escalated": r.actual_escalated,
                    "confidence": r.actual_confidence,
                    "tool_calls": r.tool_calls_count,
                    "latency_ms": r.latency_ms,
                    "estimated_cost_usd": r.estimated_cost_usd,
                    "passed": r.passed,
                    "failure_reason": r.failure_reason,
                }
                for r in rows
            ],
        )

    @app.post("/audit/run", response_model=AuditRunOut)
    async def trigger_config_audit() -> AuditRunOut:
        cfg = get_settings()
        return await run_config_audit(get_read_connector(), cfg)

    return app


app = create_app()
