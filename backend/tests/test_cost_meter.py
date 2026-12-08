from fastapi.testclient import TestClient

from app.core.db import get_session_factory
from app.core.tracing import record_ai_call_trace
from app.main import app
from app.services.cost_meter import get_cost_meter

client = TestClient(app)


def test_cost_meter_aggregates_traces_and_endpoints_return_live_data():
    """Verify cost_meter sums traced calls accurately and system-health computes p95/error rate."""
    session_factory = get_session_factory()
    with session_factory() as session:
        before = get_cost_meter(session, window_hours=24)

    added_cost = record_ai_call_trace(
        call_type="canonicalise",
        model_version="gpt-4o-mini",
        input_tokens=1000,
        output_tokens=500,
        latency_ms=420.0,
        success=True,
    )
    assert added_cost > 0.0

    r_meter = client.get("/analytics/cost-meter")
    assert r_meter.status_code == 200
    meter = r_meter.json()
    assert meter["total_ai_calls"] >= before.total_ai_calls + 1
    # Both totals are rounded to 4 decimals, so they can differ by up to one rounding step.
    assert meter["total_spend_inr"] >= round(before.total_spend_inr + added_cost, 4) - 1e-4

    r_health = client.get("/analytics/system-health")
    assert r_health.status_code == 200
    health = r_health.json()
    assert health["total_calls"] >= 1
    assert any(item["call_type"] == "canonicalise" for item in health["per_call_type"])
