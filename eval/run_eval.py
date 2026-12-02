"""CLI evaluation script for the 25-ticket benchmark (Section 17 & 18)."""

import asyncio
import sys
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings  # noqa: E402
from app.db import Base  # noqa: E402
from app.eval_runner import run_evaluation  # noqa: E402


async def main() -> int:
    settings = get_settings()
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, future=True)
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    with Session() as db:
        summary = await run_evaluation(db=db, settings=settings, use_isolated_mock_erp=True)

    print("\n=== ERP Incident Resolver Evaluation Summary ===")
    print(f"Eval Run ID:            {summary.eval_run_id}")
    print(f"LLM Mode:               {settings.effective_llm_mode}")
    print(f"Total Cases:            {summary.total_cases}")
    print(f"Passed Cases:           {summary.passed_cases}/{summary.total_cases}")
    print(f"Category Accuracy:      {summary.category_accuracy * 100:.1f}%")
    print(f"Root-Cause Accuracy:    {summary.root_cause_accuracy * 100:.1f}% (Target >= 80%)")
    print(f"Correct Action Rate:    {summary.correct_action_rate * 100:.1f}%")
    print(f"Escalation Accuracy:    {summary.correct_escalation_rate * 100:.1f}% (Target 100%)")
    print(f"Avg Tool Calls/Ticket:  {summary.avg_tool_calls}")
    print(f"Avg Latency (ms):       {summary.avg_latency_ms:.2f}")
    print(f"Avg Est Cost ($):       ${summary.avg_cost_usd:.6f}\n")

    print("| Case ID | Category | Action | Escalated | Tools | Latency (ms) | Pass |")
    print("|---|---|---|---|---|---|---|")
    for r in summary.results:
        print(
            f"| {r['case_id']} | {r['actual_category']} | {r['actual_action'] or '-'} | "
            f"{r['actual_escalated']} | {r['tool_calls']} | {r['latency_ms']:.1f} | "
            f"{'PASS' if r['passed'] else 'FAIL'} |"
        )

    failures = [r for r in summary.results if not r["passed"]]
    if failures:
        print("\nFailures:")
        for f in failures:
            print(f"- {f['case_id']}: {f['failure_reason']}")

    ok = summary.root_cause_accuracy >= 0.8 and summary.correct_escalation_rate == 1.0
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
