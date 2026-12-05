import json

from fastapi.testclient import TestClient

from app.core.db import get_session_factory
from app.main import app
from app.services.briefing_generator import (
    collect_briefing_source_facts,
    generate_hindi_briefing,
)
from app.services.llm_client import LLMCallError

client = TestClient(app)


class StubBriefingLLM:
    def __init__(self, responses: list[str]) -> None:
        self.responses = list(responses)
        self.model_version = "stub-briefing-llm-v1"
        self.calls = 0

    def complete(self, messages: list[dict[str, str]]) -> str:
        self.calls += 1
        return self.responses.pop(0)


class FailingBriefingLLM:
    model_version = "failing-briefing-llm"

    def complete(self, messages: list[dict[str, str]]) -> str:
        raise LLMCallError("LLM service unreachable")


def test_briefing_uses_grounded_llm_when_valid():
    """Valid Hindi LLM output matching source numbers is returned as mode='llm'."""
    session_factory = get_session_factory()
    with session_factory() as session:
        facts = collect_briefing_source_facts(session)
        total = facts["total_complaints"]
        auto_r = facts["auto_routed_count"]
        abstained = facts["abstained_count"]
        top_cat = facts["top_categories"][0]["category"]
        top_cnt = facts["top_categories"][0]["count"]

        stub = StubBriefingLLM(
            [
                json.dumps(
                    {
                        "briefing_hi": (
                            f"आज कुल {total} शिकायतें दर्ज हुईं, जिनमें {auto_r} स्वतः और {abstained} समीक्षा में हैं।\n"
                            f"प्रमुख श्रेणी {top_cat} में {top_cnt} मामले दर्ज किए गए।"
                        )
                    },
                    ensure_ascii=False,
                )
            ]
        )
        res = generate_hindi_briefing(session, llm_client=stub)

    assert res.generation_mode == "llm"
    assert str(total) in res.briefing_hi
    assert top_cat in res.briefing_hi
    assert res.source_facts["total_complaints"] == total


def test_hallucinated_number_triggers_retry_then_template_fallback():
    """Simulated hallucinated figure (99999) triggers retry and safe Hindi template fallback."""
    session_factory = get_session_factory()
    with session_factory() as session:
        facts = collect_briefing_source_facts(session)
        stub = StubBriefingLLM(
            [
                json.dumps({"briefing_hi": "आज कुल 99999 शिकायतें दर्ज हुईं।"}, ensure_ascii=False),
                json.dumps({"briefing_hi": "अभी भी 88888 काल्पनिक आंकड़े हैं।"}, ensure_ascii=False),
            ]
        )
        res = generate_hindi_briefing(session, llm_client=stub)

    assert stub.calls == 2
    assert res.generation_mode == "template_fallback"
    assert res.validation_notes is not None
    assert "Hallucinated numbers" in res.validation_notes
    assert str(facts["total_complaints"]) in res.briefing_hi


def test_llm_outage_falls_back_to_template_and_endpoint_succeeds():
    """LLM failure falls back gracefully to deterministic Hindi template."""
    session_factory = get_session_factory()
    with session_factory() as session:
        res = generate_hindi_briefing(session, llm_client=FailingBriefingLLM())
    assert res.generation_mode == "template_fallback"
    assert "दैनिक समीक्षा" in res.briefing_hi

    r_api = client.get("/analytics/briefing")
    assert r_api.status_code == 200
    body = r_api.json()
    assert "briefing_hi" in body and len(body["briefing_hi"]) > 20
    assert "source_facts" in body
