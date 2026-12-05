import json
import uuid
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.db import get_session_factory
from app.main import app
from app.models import (
    AuditLog,
    Grievance,
    GrievanceStatusEnum,
    InputModeEnum,
)
from app.services.canonicaliser import canonicalise_grievance
from app.services.router import route_grievance

client = TestClient(app)


class StubLLMClient:
    def __init__(self, payload: dict) -> None:
        self.payload = json.dumps(payload)
        self.model_version = "stub-router-test-v1"

    def complete(self, messages: list[dict[str, str]]) -> str:
        return self.payload


def _seed_grievance(session, text: str) -> Grievance:
    g = Grievance(
        ticket_id=f"SANKET-RTR-{uuid.uuid4().hex[:6].upper()}",
        raw_text_redacted=text,
        input_mode=InputModeEnum.text,
        language="hi",
        status=GrievanceStatusEnum.pending,
    )
    session.add(g)
    session.commit()
    session.refresh(g)
    return g


def test_high_confidence_grievance_auto_routes_and_populates_get():
    """High-confidence canonicalised grievance auto-routes with urgency, SLA, reason, and audit log."""
    stub = StubLLMClient(
        {
            "department": "JAL_NIGAM",
            "category": "Water Supply",
            "subcategory": "Handpump Repair",
            "district": "Lucknow",
            "block": "Chinhat",
            "summary": "Handpump failure in Chinhat, Lucknow.",
            "field_confidence": {
                "department": 0.94,
                "category": 0.91,
                "district": 0.96,
                "block": 0.89,
            },
        }
    )

    session_factory = get_session_factory()
    with session_factory() as session:
        g = _seed_grievance(
            session, "Lucknow Chinhat mein handpump 3 mahine se kharab hai."
        )
        ok = canonicalise_grievance(g.id, session, llm_client=stub)
        assert ok is True
        g_id = g.id

    resp = client.get(f"/grievances/{g_id}")
    assert resp.status_code == 200
    detail = resp.json()
    assert detail["status"] == "auto_routed"
    assert detail["urgency_score"] == 4
    assert detail["sla_days"] == 2
    assert detail["routing_reason"] is not None
    assert "UP Jal Nigam" in detail["routing_reason"]
    assert "Lucknow" in detail["routing_reason"]

    with session_factory() as session:
        audit = (
            session.query(AuditLog)
            .filter(AuditLog.grievance_id == g_id, AuditLog.action == "routed")
            .first()
        )
        assert audit is not None
        assert audit.confidence_at_action == 0.91


def test_low_confidence_case_abstains_naming_weak_field():
    """Simulated low district confidence (0.42) triggers abstention naming 'district' and '0.42'."""
    stub = StubLLMClient(
        {
            "department": "PWD_ROADS",
            "category": "Road Repair",
            "subcategory": None,
            "district": "Lucknow",
            "block": None,
            "summary": "Road damaged, district uncertain.",
            "field_confidence": {
                "department": 0.92,
                "category": 0.88,
                "district": 0.42,
                "block": 0.20,
            },
        }
    )

    session_factory = get_session_factory()
    with session_factory() as session:
        g = _seed_grievance(session, "Sadak kharab hai.")
        ok = canonicalise_grievance(g.id, session, llm_client=stub)
        assert ok is True
        session.refresh(g)
        assert g.status == GrievanceStatusEnum.abstained

        audit = (
            session.query(AuditLog)
            .filter(AuditLog.grievance_id == g.id, AuditLog.action == "abstained")
            .first()
        )
        assert audit is not None
        assert "district" in audit.reason.lower()
        assert "0.42" in audit.reason


def test_config_threshold_change_flips_routing_decision(tmp_path: Path):
    """Changing abstention_threshold in YAML config flips the exact same grievance's outcome."""
    stub = StubLLMClient(
        {
            "department": "UPPCL_POWER",
            "category": "Power Outage",
            "subcategory": None,
            "district": "Varanasi",
            "block": None,
            "summary": "Power outage in Varanasi.",
            "field_confidence": {
                "department": 0.85,
                "category": 0.82,
                "district": 0.80,
                "block": 0.50,
            },
        }
    )

    strict_cfg = tmp_path / "strict.yaml"
    strict_cfg.write_text(
        "domain: jansunwai_1076\nabstention_threshold: 0.95\ndepartment_sla_days:\n  UPPCL_POWER: 1\n",
        encoding="utf-8",
    )
    lenient_cfg = tmp_path / "lenient.yaml"
    lenient_cfg.write_text(
        "domain: jansunwai_1076\nabstention_threshold: 0.70\ndepartment_sla_days:\n  UPPCL_POWER: 1\n",
        encoding="utf-8",
    )

    session_factory = get_session_factory()
    with session_factory() as session:
        g = _seed_grievance(session, "Varanasi mein bijli outage hai.")
        canonicalise_grievance(g.id, session, llm_client=stub)

        res_strict = route_grievance(g.id, session, config_path=strict_cfg)
        assert res_strict.status == "abstained"

        res_lenient = route_grievance(g.id, session, config_path=lenient_cfg)
        assert res_lenient.status == "auto_routed"
