"""Evaluation runner executing the 25-ticket benchmark and computing accuracy metrics."""

import json
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

from app.agent.investigator import investigate_ticket
from app.agent.triage import run_triage
from app.config import Settings
from app.erp.base import ERPConnector
from app.erp.erpnext import ERPNextConnector
from app.erp.mock_erpnext import create_mock_erpnext_app
from app.models import AgentRun, EvalResult, Step, Ticket
from app.schemas import EvalRunSummaryOut

DEFAULT_DATASET_PATH = Path(__file__).resolve().parents[2] / "eval" / "dataset.json"


def _build_eval_connector(settings: Settings) -> ERPConnector:
    """Use isolated in-process Mock ERPNext ASGI app for reproducible evals unless pointed at real ERP."""
    mock_app = create_mock_erpnext_app()
    transport = httpx.ASGITransport(app=mock_app)
    return ERPNextConnector(
        base_url="http://mock-erpnext.local",
        api_key=settings.erp_read_api_key,
        api_secret=settings.erp_read_api_secret,
        timeout_seconds=settings.erp_timeout_seconds,
        transport=transport,
    )


def _root_cause_matches(expected: str, actual: Optional[str], expected_escalated: bool, actual_escalated: bool) -> bool:
    if expected_escalated:
        return actual_escalated
    if not actual:
        return False
    expected_tokens = [tok.strip().lower() for tok in expected.split() if tok.strip()]
    actual_lower = actual.lower()
    return all(tok in actual_lower for tok in expected_tokens)


async def run_evaluation(
    db,
    settings: Settings,
    dataset_path: Optional[Path] = None,
    use_isolated_mock_erp: bool = True,
    read_connector: Optional[ERPConnector] = None,
) -> EvalRunSummaryOut:
    path = dataset_path or DEFAULT_DATASET_PATH
    cases: List[Dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))
    eval_run_id = f"eval-{uuid.uuid4().hex[:8]}"

    connector = read_connector or (_build_eval_connector(settings) if use_isolated_mock_erp else None)
    if connector is None:
        connector = ERPNextConnector(
            base_url=settings.erp_base_url,
            api_key=settings.erp_read_api_key,
            api_secret=settings.erp_read_api_secret,
            timeout_seconds=settings.erp_timeout_seconds,
        )

    results_out: List[Dict[str, Any]] = []
    passed_count = 0
    cat_matches = 0
    rc_matches = 0
    action_matches = 0
    esc_total = 0
    esc_matches = 0
    total_tool_calls = 0
    total_latency_ms = 0.0
    total_cost_usd = 0.0

    for case in cases:
        t0 = time.perf_counter()
        ticket = Ticket(
            title=case["title"],
            description=case["description"],
            reporter=case.get("reporter", "Eval Runner"),
            erp_document_id=case.get("erp_document_id"),
            status="Investigating",
            trace_id=f"eval-{eval_run_id}-{case['case_id']}",
        )
        db.add(ticket)
        db.flush()

        triage = await run_triage(db, ticket, settings)
        ticket.category = triage.category
        ticket.priority = triage.priority
        ticket.entities_json = triage.entities.model_dump_json()

        diagnosis, proposal = await investigate_ticket(
            db=db,
            ticket=ticket,
            triage=triage,
            read_connector=connector,
            write_connector_preview=connector,
            settings=settings,
        )
        latency_ms = (time.perf_counter() - t0) * 1000.0

        runs = db.query(AgentRun).filter(AgentRun.ticket_id == ticket.id).all()
        run_ids = [r.id for r in runs]
        tool_calls = (
            db.query(Step)
            .filter(Step.run_id.in_(run_ids), Step.type == "tool_call")
            .count()
            if run_ids
            else 0
        )
        tokens_in = sum(r.tokens_in or 0 for r in runs)
        tokens_out = sum(r.tokens_out or 0 for r in runs)
        est_cost = round((tokens_in * 3.0 + tokens_out * 15.0) / 1_000_000.0, 6)

        actual_action = proposal.action_type if proposal else None
        actual_escalated = ticket.status == "Escalated"
        expected_escalated = bool(case["expected_escalated"])

        cat_ok = ticket.category == case["expected_category"]
        rc_ok = _root_cause_matches(
            case["expected_root_cause"], diagnosis.root_cause, expected_escalated, actual_escalated
        )
        action_ok = actual_action == case.get("expected_action")
        esc_ok = actual_escalated == expected_escalated
        passed = cat_ok and rc_ok and action_ok and esc_ok

        failure_reasons = []
        if not cat_ok:
            failure_reasons.append(f"category: expected {case['expected_category']}, got {ticket.category}")
        if not rc_ok:
            failure_reasons.append(f"root_cause mismatch: got '{diagnosis.root_cause}'")
        if not action_ok:
            failure_reasons.append(f"action: expected {case.get('expected_action')}, got {actual_action}")
        if not esc_ok:
            failure_reasons.append(f"escalation: expected {expected_escalated}, got {actual_escalated}")

        row = EvalResult(
            eval_run_id=eval_run_id,
            case_id=case["case_id"],
            ticket_title=case["title"],
            ticket_text=case["description"],
            expected_category=case["expected_category"],
            expected_root_cause=case["expected_root_cause"],
            expected_action=case.get("expected_action"),
            expected_escalated=expected_escalated,
            actual_category=ticket.category,
            actual_root_cause=diagnosis.root_cause,
            actual_action=actual_action,
            actual_escalated=actual_escalated,
            actual_confidence=ticket.confidence,
            category_match=cat_ok,
            root_cause_match=rc_ok,
            action_match=action_ok,
            escalation_match=esc_ok,
            passed=passed,
            failure_reason="; ".join(failure_reasons) if failure_reasons else None,
            tool_calls_count=tool_calls,
            latency_ms=round(latency_ms, 2),
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            estimated_cost_usd=est_cost,
        )
        db.add(row)

        if passed:
            passed_count += 1
        if cat_ok:
            cat_matches += 1
        if rc_ok:
            rc_matches += 1
        if action_ok:
            action_matches += 1
        if expected_escalated:
            esc_total += 1
            if esc_ok:
                esc_matches += 1

        total_tool_calls += tool_calls
        total_latency_ms += latency_ms
        total_cost_usd += est_cost

        results_out.append(
            {
                "case_id": case["case_id"],
                "title": case["title"],
                "expected_category": case["expected_category"],
                "actual_category": ticket.category,
                "expected_action": case.get("expected_action"),
                "actual_action": actual_action,
                "expected_escalated": expected_escalated,
                "actual_escalated": actual_escalated,
                "confidence": ticket.confidence,
                "tool_calls": tool_calls,
                "latency_ms": round(latency_ms, 2),
                "estimated_cost_usd": est_cost,
                "passed": passed,
                "failure_reason": row.failure_reason,
            }
        )

    db.commit()
    total = len(cases) or 1
    return EvalRunSummaryOut(
        eval_run_id=eval_run_id,
        total_cases=len(cases),
        passed_cases=passed_count,
        category_accuracy=round(cat_matches / total, 3),
        root_cause_accuracy=round(rc_matches / total, 3),
        correct_action_rate=round(action_matches / total, 3),
        correct_escalation_rate=round((esc_matches / esc_total) if esc_total else 1.0, 3),
        avg_tool_calls=round(total_tool_calls / total, 2),
        avg_latency_ms=round(total_latency_ms / total, 2),
        avg_cost_usd=round(total_cost_usd / total, 6),
        results=results_out,
    )
