"""Isolated Approval Executor: the ONLY component allowed to perform ERP write actions."""

import json
from typing import Any, Dict

from app.erp.base import ERPConnector, ERPConnectorError
from app.logging_config import get_logger
from app.models import AgentRun, Feedback, Proposal, Step, Ticket, utcnow
from app.schemas import ALLOWED_WRITE_ACTIONS, ProposedActionSpec

logger = get_logger(__name__)


class ApprovalExecutionError(Exception):
    """Raised when a proposal cannot be approved or executed."""


class ApprovalExecutor:
    """Executes approved proposals against the write-credentialed ERPConnector."""

    def __init__(self, write_connector: ERPConnector):
        self.write_connector = write_connector

    def _record_decision_step(
        self,
        db,
        ticket: Ticket,
        step_name: str,
        input_payload: Dict[str, Any],
        output_payload: Dict[str, Any],
    ) -> None:
        run = (
            db.query(AgentRun)
            .filter(AgentRun.ticket_id == ticket.id)
            .order_by(AgentRun.id.desc())
            .first()
        )
        if run is None:
            run = AgentRun(
                ticket_id=ticket.id,
                stage="approval",
                model="human-in-the-loop",
                started_at=utcnow(),
                finished_at=utcnow(),
                outcome="completed",
            )
            db.add(run)
            db.flush()

        db.add(
            Step(
                run_id=run.id,
                type="model_message",
                name=step_name,
                input_json=json.dumps(input_payload, default=str),
                output_json=json.dumps(output_payload, default=str),
            )
        )
        db.flush()

    async def approve_and_execute(
        self,
        db,
        proposal: Proposal,
        decided_by: str,
        edited_reply: str | None = None,
        rating: int | None = None,
        comment: str | None = None,
    ) -> Proposal:
        if proposal.status not in ("pending", "approved"):
            raise ApprovalExecutionError(
                f"Proposal {proposal.id} has status '{proposal.status}' and cannot be approved."
            )

        if proposal.action_type not in ALLOWED_WRITE_ACTIONS:
            raise ApprovalExecutionError(
                f"Action '{proposal.action_type}' is not in the whitelisted write actions."
            )

        params = json.loads(proposal.params_json)
        spec = ProposedActionSpec(
            action_type=proposal.action_type,  # type: ignore[arg-type]
            params=params,
            explanation=proposal.explanation,
        )

        ticket = db.query(Ticket).filter(Ticket.id == proposal.ticket_id).first()
        if ticket is None:
            raise ApprovalExecutionError(f"Ticket {proposal.ticket_id} not found")

        if edited_reply is not None or rating is not None or comment is not None:
            if edited_reply is not None:
                ticket.user_reply_draft = edited_reply
            db.add(
                Feedback(
                    ticket_id=ticket.id,
                    rating=rating,
                    edited_reply=edited_reply,
                    comment=comment or "Edited/rated during approval",
                )
            )

        proposal.status = "approved"
        proposal.decided_by = decided_by
        proposal.decided_at = utcnow()
        db.flush()

        try:
            if spec.action_type == "update_credit_limit":
                result = await self.write_connector.update_credit_limit(
                    customer=str(params["customer"]),
                    new_limit=float(params["new_limit"]),
                )
            elif spec.action_type == "create_material_request":
                result = await self.write_connector.create_material_request(
                    item=str(params["item"]),
                    qty=float(params["qty"]),
                    warehouse=str(params["warehouse"]),
                )
            elif spec.action_type == "add_user_role":
                result = await self.write_connector.add_user_role(
                    user=str(params["user"]),
                    role=str(params["role"]),
                )
            elif spec.action_type == "update_frozen_date":
                result = await self.write_connector.update_frozen_date(
                    date=str(params["date"]),
                )
            elif spec.action_type == "set_valuation_rate":
                result = await self.write_connector.set_valuation_rate(
                    item=str(params["item"]),
                    rate=float(params["rate"]),
                )
            else:  # pragma: no cover
                raise ApprovalExecutionError(f"Unsupported action_type: {spec.action_type}")

            proposal.status = "executed"
            proposal.execution_result_json = json.dumps(result, default=str)
            ticket.status = "Resolved"
            ticket.resolved_at = utcnow()

            self._record_decision_step(
                db,
                ticket,
                "proposal_approved_and_executed",
                {"proposal_id": proposal.id, "action_type": proposal.action_type, "params": params, "decided_by": decided_by},
                {"status": "executed", "result": result},
            )
            db.flush()
            return proposal

        except ERPConnectorError as exc:
            proposal.status = "failed"
            proposal.reason = str(exc)
            proposal.execution_result_json = json.dumps({"error": str(exc), "status_code": exc.status_code})
            self._record_decision_step(
                db,
                ticket,
                "proposal_execution_failed",
                {"proposal_id": proposal.id, "action_type": proposal.action_type, "params": params, "decided_by": decided_by},
                {"status": "failed", "error": str(exc)},
            )
            db.flush()
            return proposal

    def reject(
        self,
        db,
        proposal: Proposal,
        decided_by: str,
        reason: str,
        rating: int | None = None,
    ) -> Proposal:
        if proposal.status != "pending":
            raise ApprovalExecutionError(
                f"Proposal {proposal.id} has status '{proposal.status}' and cannot be rejected."
            )

        ticket = db.query(Ticket).filter(Ticket.id == proposal.ticket_id).first()
        if ticket is None:
            raise ApprovalExecutionError(f"Ticket {proposal.ticket_id} not found")

        proposal.status = "rejected"
        proposal.decided_by = decided_by
        proposal.decided_at = utcnow()
        proposal.reason = reason

        ticket.status = "Rejected"
        ticket.resolved_at = utcnow()

        db.add(
            Feedback(
                ticket_id=ticket.id,
                rating=rating,
                comment=f"Rejected by {decided_by}: {reason}",
            )
        )
        self._record_decision_step(
            db,
            ticket,
            "proposal_rejected",
            {"proposal_id": proposal.id, "decided_by": decided_by},
            {"status": "rejected", "reason": reason},
        )
        db.flush()
        return proposal

    async def edit(
        self,
        db,
        proposal: Proposal,
        decided_by: str,
        edited_reply: str,
        comment: str | None = None,
        rating: int | None = None,
        params: Dict[str, Any] | None = None,
        approve_after_edit: bool = False,
    ) -> Proposal:
        if proposal.status != "pending":
            raise ApprovalExecutionError(
                f"Proposal {proposal.id} has status '{proposal.status}' and cannot be edited."
            )

        ticket = db.query(Ticket).filter(Ticket.id == proposal.ticket_id).first()
        if ticket is None:
            raise ApprovalExecutionError(f"Ticket {proposal.ticket_id} not found")

        ticket.user_reply_draft = edited_reply
        if params is not None:
            ProposedActionSpec(
                action_type=proposal.action_type,  # type: ignore[arg-type]
                params=params,
                explanation=proposal.explanation,
            )
            proposal.params_json = json.dumps(params, default=str)
            proposal.api_preview_json = json.dumps(
                self.write_connector.describe_write_action(proposal.action_type, params),
                default=str,
            )

        db.add(
            Feedback(
                ticket_id=ticket.id,
                rating=rating,
                edited_reply=edited_reply,
                comment=comment or f"Edited by {decided_by}",
            )
        )
        self._record_decision_step(
            db,
            ticket,
            "proposal_edited",
            {"proposal_id": proposal.id, "decided_by": decided_by, "params": params},
            {"edited_reply": edited_reply, "approve_after_edit": approve_after_edit},
        )
        db.flush()

        if approve_after_edit:
            return await self.approve_and_execute(
                db=db,
                proposal=proposal,
                decided_by=decided_by,
                edited_reply=None,
                rating=None,
                comment=None,
            )
        return proposal
