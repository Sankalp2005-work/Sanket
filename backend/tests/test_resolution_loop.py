"""Closing the loop: Resolution Integrity Check, officer resolve, citizen confirm/reopen."""

import uuid

import pytest
from fastapi.testclient import TestClient

from app.core.db import get_session_factory
from app.main import app
from app.models import AuditLog, Department, Grievance, GrievanceStatusEnum, InputModeEnum
from app.services.domain_loader import DOMAINS_DIR, parse_and_validate_domain_yaml
from app.services.resolution_integrity import assess_resolution, similarity
from app.services.sentinel import sentinel_for_domain

client = TestClient(app)

COMPLAINT = "Lucknow ke ward 12 mein sarkari handpump 3 mahine se kharab hai, ganda paani aa raha hai"
SPECIFIC_REPLY = (
    "JE visited ward 12 on 5 Dec, replaced the handpump cylinder and 2 pipes; "
    "water tested clean. Photo attached."
)
STOCK_REPLY = "शिकायत का निस्तारण कर दिया गया है।"


@pytest.fixture(scope="module")
def sentinel():
    text = (DOMAINS_DIR / "jansunwai_1076.yaml").read_text(encoding="utf-8")
    return sentinel_for_domain(parse_and_validate_domain_yaml(text))


# ----------------------------------------------------------------------------- pure checks
def test_specific_reply_passes_with_reasons(sentinel):
    r = assess_resolution(SPECIFIC_REPLY, COMPLAINT, "JAL_NIGAM", sentinel)
    assert r.verdict == "specific" and r.score >= 80 and not r.flags
    assert "Reports a concrete action" in r.strengths
    assert "Refers to the problem the citizen described" in r.strengths


def test_stock_phrase_is_flagged(sentinel):
    r = assess_resolution(STOCK_REPLY, COMPLAINT, "JAL_NIGAM", sentinel)
    assert r.verdict == "needs_review"
    assert {"too_short", "generic_only"} <= {f.code for f in r.flags}


def test_copy_paste_across_complaints_is_detected(sentinel):
    prior = [STOCK_REPLY, STOCK_REPLY.replace("।", ""), "Road patch work done near school gate"]
    r = assess_resolution(STOCK_REPLY, COMPLAINT, "JAL_NIGAM", sentinel, prior)
    assert r.similar_replies == 2 and "copy_paste" in {f.code for f in r.flags}
    # Digits are folded, so changing only the date does not hide a copy-paste.
    assert similarity("Handpump repaired on 03/12 by JE", "Handpump repaired on 05/12 by JE") > 0.9


def test_promise_of_future_work_is_not_a_resolution(sentinel):
    r = assess_resolution(
        "Handpump ki marammat jald hi kar di jayegi, JE ko nirdesh diya gaya hai",
        COMPLAINT,
        "JAL_NIGAM",
        sentinel,
    )
    assert r.verdict == "needs_review" and "promise_not_done" in {f.code for f in r.flags}


def test_reply_about_another_department_is_off_topic(sentinel):
    r = assess_resolution(
        "Transformer replaced by lineman on 3 Dec and power supply restored in the area",
        COMPLAINT,
        "JAL_NIGAM",
        sentinel,
    )
    assert r.verdict == "needs_review" and r.note_department == "UPPCL_POWER"
    assert "off_topic" in {f.code for f in r.flags}


# ----------------------------------------------------------------------------- API flow
def _routed_grievance() -> tuple[int, str]:
    with get_session_factory()() as db:
        jal = db.query(Department).filter(Department.code == "JAL_NIGAM").one()
        g = Grievance(
            ticket_id=f"SANKET-2026-T{uuid.uuid4().hex[:5].upper()}",
            raw_text_redacted=COMPLAINT,
            input_mode=InputModeEnum.text,
            language="hi",
            domain="jansunwai_1076",
            department_id=jal.id,
            category="Handpump Repair",
            sla_days=3,
            status=GrievanceStatusEnum.auto_routed,
        )
        db.add(g)
        db.flush()
        db.add(AuditLog(grievance_id=g.id, action="created", actor="citizen", reason="test"))
        db.add(AuditLog(grievance_id=g.id, action="routed", actor="ai", reason="test"))
        db.commit()
        return g.id, g.ticket_id


def test_flagged_reply_needs_acknowledgement_then_citizen_reopens_and_confirms():
    gid, ticket = _routed_grievance()

    # Live check is a dry run.
    check = client.post(f"/grievances/{gid}/resolution-check", json={"note": STOCK_REPLY})
    assert check.status_code == 200 and check.json()["report"]["verdict"] == "needs_review"

    # A flagged reply is refused unless the officer acknowledges the flags.
    refused = client.post(f"/grievances/{gid}/resolve", json={"note": STOCK_REPLY})
    assert refused.status_code == 422
    accepted = client.post(
        f"/grievances/{gid}/resolve",
        json={"note": STOCK_REPLY, "officer_id": "officer_jal_07", "acknowledge_flags": True},
    )
    assert accepted.status_code == 200
    body = accepted.json()
    assert body["status"] == "resolved" and body["resolution"]["flags_acknowledged"] is True

    # Public tracking: no complaint text, Hindi labels, feedback open.
    tracked = client.get(f"/track/{ticket.lower()}").json()
    assert tracked["stage_hi"] == "आपकी पुष्टि की प्रतीक्षा" and tracked["feedback_allowed"] is True
    assert "ganda paani" not in str(tracked) and "raw_text" not in str(tracked)  # no complaint text
    assert [e["event"] for e in tracked["timeline"]] == ["created", "routed", "resolved"]

    # Citizen: not solved -> reopened; a reason is mandatory.
    assert client.post(f"/track/{ticket}/feedback", json={"satisfied": False}).status_code == 422
    reopened = client.post(
        f"/track/{ticket}/feedback",
        json={"satisfied": False, "reason": "no_site_visit", "comment": "Call me on 9876543210"},
    ).json()
    assert reopened["status"] == "reopened" and reopened["feedback_allowed"] is False
    history = client.get(f"/grievances/{gid}/resolutions").json()
    assert "9876543210" not in history[-1]["feedback_comment_redacted"]  # PII redacted

    # Second, specific reply passes without acknowledgement; citizen confirms -> closed.
    ok = client.post(
        f"/grievances/{gid}/resolve", json={"note": SPECIFIC_REPLY, "officer_id": "officer_jal_07"}
    )
    assert ok.status_code == 200 and ok.json()["resolution"]["integrity_verdict"] == "specific"
    closed = client.post(f"/track/{ticket}/feedback", json={"satisfied": True}).json()
    assert closed["status"] == "closed" and closed["stage_en"] == "Closed"
    assert client.post(f"/track/{ticket}/feedback", json={"satisfied": True}).status_code == 409

    actions = [e["action"] for e in client.get(f"/grievances/{gid}/audit").json()]
    assert actions[-4:] == ["resolved", "reopened", "resolved", "closed"]


def test_unassigned_ticket_cannot_be_resolved_and_unknown_ticket_404s():
    with get_session_factory()() as db:
        g = Grievance(
            ticket_id=f"SANKET-2026-U{uuid.uuid4().hex[:5].upper()}",
            raw_text_redacted="kuch samajh nahi aa raha",
            input_mode=InputModeEnum.text,
            language="hi",
            status=GrievanceStatusEnum.abstained,
        )
        db.add(g)
        db.commit()
        gid = g.id
    assert client.post(f"/grievances/{gid}/resolve", json={"note": SPECIFIC_REPLY}).status_code == 409
    assert client.get("/track/SANKET-2026-NOPE00").status_code == 404


def test_resolution_quality_summary():
    gid, _ = _routed_grievance()
    client.post(
        f"/grievances/{gid}/resolve",
        json={"note": STOCK_REPLY, "acknowledge_flags": True},
    )
    q = client.get("/analytics/resolution-quality").json()
    assert q["total_resolutions"] >= 1 and q["flagged"] >= 1
    jal = next(d for d in q["by_department"] if d["department_code"] == "JAL_NIGAM")
    assert jal["resolutions"] >= 1 and 0.0 <= jal["flagged_rate"] <= 1.0
