import json
import uuid

from fastapi.testclient import TestClient

from app.core.db import get_session_factory
from app.main import app
from app.models import (
    AuditLog,
    Department,
    Grievance,
    GrievanceStatusEnum,
    InputModeEnum,
)
from app.services.canonicaliser import canonicalise_grievance

client = TestClient(app)


class StubLLMClient:
    model_version = "stub-override-test-v1"

    def complete(self, messages: list[dict[str, str]]) -> str:
        return json.dumps(
            {
                "department": "JAL_NIGAM",
                "category": "Drainage",
                "subcategory": None,
                "district": "Lucknow",
                "block": None,
                "summary": "Drainage overflow near road in Lucknow.",
                "field_confidence": {
                    "department": 0.65,
                    "category": 0.80,
                    "district": 0.90,
                    "block": 0.30,
                },
            }
        )


def test_override_requires_non_empty_reason_and_preserves_ai_audit():
    """Override rejects blank reason with 422; valid override updates grievance & appends audit row."""
    session_factory = get_session_factory()
    with session_factory() as session:
        g = Grievance(
            ticket_id=f"SANKET-OVR-{uuid.uuid4().hex[:6].upper()}",
            raw_text_redacted="Lucknow mein naali tootne se sadak par paani bhar gaya hai.",
            input_mode=InputModeEnum.text,
            language="hi",
            status=GrievanceStatusEnum.pending,
        )
        session.add(g)
        session.flush()
        session.add(
            AuditLog(
                grievance_id=g.id,
                action="created",
                actor="citizen",
                reason="Submitted via test",
            )
        )
        session.commit()
        g_id = g.id

        ok = canonicalise_grievance(g_id, session, llm_client=StubLLMClient())
        assert ok is True

        pwd = session.query(Department).filter(Department.code == "PWD_ROADS").first()
        assert pwd is not None
        pwd_id = pwd.id

    # Blank / whitespace / short reasons must be rejected
    for bad_reason in ("", "   ", "ok"):
        bad_resp = client.patch(
            f"/grievances/{g_id}/override",
            json={"new_department_id": pwd_id, "reason": bad_reason},
        )
        assert bad_resp.status_code == 422

    # Valid override succeeds
    ok_resp = client.patch(
        f"/grievances/{g_id}/override",
        json={
            "new_department_id": pwd_id,
            "reason": "Wrong Department: Road drainage damage belongs to PWD Roads.",
            "officer_id": "officer_lucknow_01",
        },
    )
    assert ok_resp.status_code == 200
    updated = ok_resp.json()
    assert updated["status"] == "overridden"
    assert updated["department_id"] == pwd_id
    assert updated["department_code"] == "PWD_ROADS"

    # Full audit history must retain original AI decision AND new override
    audit_resp = client.get(f"/grievances/{g_id}/audit")
    assert audit_resp.status_code == 200
    entries = audit_resp.json()
    actions = [e["action"] for e in entries]
    # The dual-key verdict (Sentinel's independent check) sits between the AI decision
    # and the gate; the override contract is about the rest of the sequence.
    assert any(a.startswith("dual_key_") for a in actions)
    core = [a for a in actions if not a.startswith("dual_key_")]
    assert core == ["created", "ai_canonicalised", "abstained", "overridden"]

    ai_abstain = next(e for e in entries if e["action"] == "abstained")
    override_entry = next(e for e in entries if e["action"] == "overridden")
    assert ai_abstain["actor"] == "ai"
    # The LLM said 0.65; a dual-key veto may only lower the gated confidence, never raise it.
    assert 0.0 < ai_abstain["confidence_at_action"] <= 0.65
    assert override_entry["actor"] == "officer_lucknow_01"
    assert override_entry["confidence_at_action"] is None
    assert "Wrong Department" in override_entry["reason"]
