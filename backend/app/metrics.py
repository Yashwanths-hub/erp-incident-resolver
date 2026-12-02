"""Dashboard metrics calculation (Section 6.6 & 18)."""

from typing import Dict

from app.models import AgentRun, Proposal, Ticket
from app.schemas import MetricsOut


def compute_metrics(db, minutes_per_ticket: float = 25.0) -> MetricsOut:
    tickets = db.query(Ticket).all()
    runs = db.query(AgentRun).all()
    proposals = db.query(Proposal).all()

    total_tickets = len(tickets)
    by_status: Dict[str, int] = {}
    by_category: Dict[str, int] = {}
    diagnosed_count = 0
    escalated_count = 0

    for t in tickets:
        by_status[t.status] = by_status.get(t.status, 0) + 1
        cat = t.category or "Uncategorized"
        by_category[cat] = by_category.get(cat, 0) + 1
        if t.status in ("Awaiting Approval", "Resolved", "Rejected") and t.root_cause:
            diagnosed_count += 1
        if t.status == "Escalated":
            escalated_count += 1

    decided_proposals = [p for p in proposals if p.status in ("approved", "executed", "rejected")]
    approved_proposals = [p for p in proposals if p.status in ("approved", "executed")]
    approval_rate = (len(approved_proposals) / len(decided_proposals)) if decided_proposals else 0.0

    auto_diagnosis_rate = (diagnosed_count / total_tickets) if total_tickets else 0.0
    escalation_rate = (escalated_count / total_tickets) if total_tickets else 0.0

    # Average diagnosis latency from investigation runs
    latencies = []
    total_tokens_in = 0
    total_tokens_out = 0
    for r in runs:
        total_tokens_in += r.tokens_in or 0
        total_tokens_out += r.tokens_out or 0
        if r.stage == "investigation" and r.started_at and r.finished_at:
            delta = (r.finished_at - r.started_at).total_seconds()
            latencies.append(max(delta, 0.0))

    avg_latency = (sum(latencies) / len(latencies)) if latencies else 0.0

    # Time saved: diagnosed/resolved tickets save ~25 mins per L1/L2 ticket (configurable)
    resolved_or_diagnosed = len([t for t in tickets if t.status in ("Awaiting Approval", "Resolved")])
    estimated_hours_saved = round((resolved_or_diagnosed * minutes_per_ticket) / 60.0, 2)

    # Approximate blended token cost estimate ($3/1M input, $15/1M output for Sonnet-tier)
    est_cost = round((total_tokens_in * 3.0 + total_tokens_out * 15.0) / 1_000_000.0, 4)

    return MetricsOut(
        total_tickets=total_tickets,
        by_status=by_status,
        by_category=by_category,
        auto_diagnosis_rate=round(auto_diagnosis_rate, 3),
        approval_rate=round(approval_rate, 3),
        escalation_rate=round(escalation_rate, 3),
        avg_time_to_diagnosis_seconds=round(avg_latency, 3),
        minutes_per_ticket_assumed=minutes_per_ticket,
        estimated_hours_saved=estimated_hours_saved,
        total_tokens_in=total_tokens_in,
        total_tokens_out=total_tokens_out,
        estimated_total_cost_usd=est_cost,
    )
