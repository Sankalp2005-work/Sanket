import json
import uuid

import app.core.tracing as tracing_mod
from app.core.db import get_session_factory
from app.models import AICallTrace, Grievance, GrievanceStatusEnum, InputModeEnum
from app.services.canonicaliser import canonicalise_grievance


class StubTracedLLM:
    model_version = "gpt-4o-mini-trace-test"

    def __init__(self) -> None:
        self.last_usage = {"input_tokens": 310, "output_tokens": 95}

    def complete(self, messages: list[dict[str, str]]) -> str:
        return json.dumps(
            {
                "department": "JAL_NIGAM",
                "category": "Water Supply",
                "subcategory": None,
                "district": "Lucknow",
                "block": "Chinhat",
                "summary": "Handpump broken in Chinhat, Lucknow.",
                "field_confidence": {
                    "department": 0.95,
                    "category": 0.92,
                    "district": 0.93,
                    "block": 0.88,
                },
            }
        )


def test_canonicaliser_writes_trace_and_langfuse_outage_does_not_fail_pipeline(monkeypatch):
    """Simulated Langfuse outage must not block canonicalisation; local trace still records."""

    def broken_langfuse(**kwargs):
        raise ConnectionError("Simulated Langfuse cloud outage")

    monkeypatch.setattr(tracing_mod, "_send_to_langfuse", broken_langfuse)

    session_factory = get_session_factory()
    with session_factory() as session:
        g = Grievance(
            ticket_id=f"SANKET-TRC-{uuid.uuid4().hex[:6].upper()}",
            raw_text_redacted="Lucknow Chinhat handpump repair needed.",
            input_mode=InputModeEnum.text,
            language="en",
            status=GrievanceStatusEnum.pending,
        )
        session.add(g)
        session.commit()
        g_id = g.id

        ok = canonicalise_grievance(g_id, session, llm_client=StubTracedLLM())
        assert ok is True

        trace = (
            session.query(AICallTrace)
            .filter(AICallTrace.grievance_id == g_id, AICallTrace.call_type == "canonicalise")
            .first()
        )
        assert trace is not None
        assert trace.model_version == "gpt-4o-mini-trace-test"
        assert trace.input_tokens == 310
        assert trace.output_tokens == 95
        assert trace.cost_inr > 0.0
        assert trace.success is True
