import json
import uuid

from app.core.db import get_session_factory
from app.models import (
    AuditLog,
    Department,
    District,
    Grievance,
    GrievanceFieldConfidence,
    GrievanceStatusEnum,
    InputModeEnum,
)
from app.services.canonicaliser import canonicalise_grievance
from app.services.llm_client import LLMCallError
from app.services.pii_redactor import redact


class StubLLMClient:
    def __init__(self, responses: list[str], model_version: str = "test-llm-v1") -> None:
        self.responses = list(responses)
        self.model_version = model_version
        self.calls: list[list[dict[str, str]]] = []

    def complete(self, messages: list[dict[str, str]]) -> str:
        self.calls.append(messages)
        if not self.responses:
            raise RuntimeError("No more stub responses")
        return self.responses.pop(0)


class FailingLLMClient:
    model_version = "failing-llm-v1"

    def complete(self, messages: list[dict[str, str]]) -> str:
        raise LLMCallError("Upstream 503 rate limit")


def _insert_redacted_grievance(session, raw_text: str) -> Grievance:
    red = redact(raw_text)
    grievance = Grievance(
        ticket_id=f"SANKET-TEST-{uuid.uuid4().hex[:6].upper()}",
        raw_text_redacted=red.redacted_text,
        input_mode=InputModeEnum.text,
        language="hi",
        status=GrievanceStatusEnum.pending,
    )
    session.add(grievance)
    session.commit()
    session.refresh(grievance)
    return grievance


def test_canonicalise_valid_hindi_handpump_grievance():
    """Valid LLM JSON resolves seeded department/district, saves confidences & audit log."""
    raw = "Mera naam Ramesh Kumar, phone 9876543210. Lucknow ke Chinhat mein handpump 3 mahine se kharab hai."
    valid_json = json.dumps(
        {
            "department": "JAL_NIGAM",
            "category": "Water Supply",
            "subcategory": "Handpump Repair",
            "district": "Lucknow",
            "block": "Chinhat",
            "summary": "Handpump in Chinhat, Lucknow broken for 3 months.",
            "field_confidence": {
                "department": 0.94,
                "category": 0.91,
                "district": 0.96,
                "block": 0.89,
            },
        }
    )
    stub = StubLLMClient([valid_json], model_version="gpt-4o-mini-test")

    session_factory = get_session_factory()
    with session_factory() as session:
        grievance = _insert_redacted_grievance(session, raw)
        ok = canonicalise_grievance(grievance.id, session, llm_client=stub)
        assert ok is True
        assert len(stub.calls) == 1

        # Verify PII never reached the LLM prompt
        prompt_blob = json.dumps(stub.calls[0])
        assert "Ramesh Kumar" not in prompt_blob
        assert "9876543210" not in prompt_blob
        assert "[NAME_REDACTED]" in prompt_blob
        assert "[PHONE_REDACTED]" in prompt_blob

        session.refresh(grievance)
        dept = session.get(Department, grievance.department_id)
        dist = session.get(District, grievance.district_id)
        assert dept is not None and dept.code == "JAL_NIGAM"
        assert dist is not None and dist.name == "Lucknow"
        assert grievance.category == "Water Supply"
        assert grievance.subcategory == "Handpump Repair"

        confs = (
            session.query(GrievanceFieldConfidence)
            .filter(GrievanceFieldConfidence.grievance_id == grievance.id)
            .all()
        )
        assert {c.field_name: c.confidence_value for c in confs} == {
            "department": 0.94,
            "category": 0.91,
            "district": 0.96,
            "block": 0.89,
        }

        audit = (
            session.query(AuditLog)
            .filter(
                AuditLog.grievance_id == grievance.id,
                AuditLog.action == "ai_canonicalised",
            )
            .first()
        )
        assert audit is not None
        assert audit.model_version == "gpt-4o-mini-test"
        assert audit.confidence_at_action == 0.89


def test_malformed_json_triggers_single_retry_and_recovers():
    """Malformed first output triggers 1 retry with validation error and succeeds on 2nd attempt."""
    valid_json = json.dumps(
        {
            "department": "PWD_ROADS",
            "category": "Road Repair",
            "subcategory": None,
            "district": "Sultanpur",
            "block": "Kurebhar",
            "summary": "Damaged road in Kurebhar block, Sultanpur.",
            "field_confidence": {
                "department": 0.88,
                "category": 0.85,
                "district": 0.90,
                "block": 0.82,
            },
        }
    )
    stub = StubLLMClient(["NOT_JSON {{{", valid_json])

    session_factory = get_session_factory()
    with session_factory() as session:
        grievance = _insert_redacted_grievance(
            session, "Sultanpur ke Kurebhar mein sadak toot gayi hai."
        )
        ok = canonicalise_grievance(grievance.id, session, llm_client=stub)
        assert ok is True
        assert len(stub.calls) == 2
        assert "Invalid JSON" in stub.calls[1][-1]["content"]


def test_double_failure_or_invented_department_abstains_honestly():
    """Invented department on retry also fails -> marks abstained + canonicalisation_failed audit."""
    invented_dept_json = json.dumps(
        {
            "department": "SPACE_MINISTRY",
            "category": "Satellites",
            "subcategory": None,
            "district": None,
            "block": None,
            "summary": "Unknown",
            "field_confidence": {
                "department": 0.9,
                "category": 0.9,
                "district": 0.2,
                "block": 0.2,
            },
        }
    )
    stub = StubLLMClient(["broken json", invented_dept_json])

    session_factory = get_session_factory()
    with session_factory() as session:
        grievance = _insert_redacted_grievance(session, "Kuch samasya hai.")
        ok = canonicalise_grievance(grievance.id, session, llm_client=stub)
        assert ok is False
        assert len(stub.calls) == 2

        session.refresh(grievance)
        assert grievance.status == GrievanceStatusEnum.abstained
        assert grievance.department_id is None

        audit = (
            session.query(AuditLog)
            .filter(
                AuditLog.grievance_id == grievance.id,
                AuditLog.action == "canonicalisation_failed",
            )
            .first()
        )
        assert audit is not None
        assert "Unknown department" in audit.reason


def test_llm_api_failure_abstains_with_unavailable_reason():
    """Upstream LLMCallError marks status='abstained' with distinct API failure reason."""
    session_factory = get_session_factory()
    with session_factory() as session:
        grievance = _insert_redacted_grievance(session, "Bijli nahi aa rahi hai.")
        ok = canonicalise_grievance(
            grievance.id, session, llm_client=FailingLLMClient()
        )
        assert ok is False
        session.refresh(grievance)
        assert grievance.status == GrievanceStatusEnum.abstained

        audit = (
            session.query(AuditLog)
            .filter(
                AuditLog.grievance_id == grievance.id,
                AuditLog.action == "canonicalisation_failed",
            )
            .first()
        )
        assert audit is not None
        assert "LLM API unavailable" in audit.reason
