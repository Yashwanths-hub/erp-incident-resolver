"""Pytest verification of the 25-ticket evaluation benchmark (Section 17 & 18)."""


def test_25_ticket_evaluation_meets_prd_targets(test_env):
    client = test_env["client"]
    resp = client.post("/eval/run")
    assert resp.status_code == 200
    summary = resp.json()
    assert summary["total_cases"] == 25
    assert summary["root_cause_accuracy"] >= 0.8
    assert summary["correct_escalation_rate"] == 1.0
    assert summary["category_accuracy"] >= 0.8
    assert summary["correct_action_rate"] >= 0.8
    assert summary["avg_latency_ms"] < 60000

    # Verify GET /eval/results returns the persisted run
    latest = client.get("/eval/results")
    assert latest.status_code == 200
    assert latest.json()["eval_run_id"] == summary["eval_run_id"]
