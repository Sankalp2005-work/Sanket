"""Verification call: an officer marks a complaint resolved -> SANKET rings the citizen."""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.db import get_session_factory
from app.main import app
from app.models import AuditLog, Grievance, GrievanceStatusEnum
from app.services import contact_vault, resolution_call
from tests.test_channels import _grievance, _phone, _resolve

client = TestClient(app)


@pytest.fixture(autouse=True)
def _calls_on(monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setenv("RESOLUTION_CALL_ENABLED", "true")
    get_settings.cache_clear()
    yield
    monkeypatch.setenv("RESOLUTION_CALL_ENABLED", "false")
    get_settings.cache_clear()


def _linked(status=GrievanceStatusEnum.auto_routed, verified=True) -> tuple[int, str, str]:
    gid, ticket = _grievance(status)
    phone = _phone()
    with get_session_factory()() as db:
        g = db.get(Grievance, gid)
        contact_vault.link_contact(db, g, contact_vault.normalise_indian_mobile(phone),
                                   channel="intake" if not verified else "whatsapp", verified=verified, opt_in=True)
    return gid, ticket, phone


def _form(phone: str, sid: str, **extra: str) -> dict:
    return {"CallSid": sid, "From": "+15005550006", "To": f"+91{phone}", "Direction": "outbound-api", **extra}


def _post(path: str, form: dict) -> str:
    r = client.post(path, data=form, headers={"X-Sanket-Simulator": "1"})
    assert r.status_code == 200, r.text
    return r.text


def _actions(gid: int) -> list[str]:
    with get_session_factory()() as db:
        return [a.action for a in db.execute(select(AuditLog).where(AuditLog.grievance_id == gid)).scalars()]


def _status(gid: int) -> GrievanceStatusEnum:
    with get_session_factory()() as db:
        return db.get(Grievance, gid).status


def _ring(phone: str) -> dict:
    r = client.get("/dev/verification-call", params={"phone": phone})
    assert r.status_code == 200, r.text
    return r.json()


def _answer(phone: str) -> str:
    r = client.post("/dev/verification-call/answer", json={"phone": phone})
    assert r.status_code == 200, r.text
    return r.json()["path"]


# ----------------------------------------------------------------------------- understanding answers
def test_understands_keypad_and_spoken_hindi_hinglish_answers():
    u = resolution_call.understand
    assert u("1", "") == "yes" and u("2", "") == "no" and u("3", "") == "ask"
    assert u("", "हाँ, ठीक हो गया") == "yes"
    assert u("", "haan ho gaya bhai, dhanyavad") == "yes"
    assert u("", "ठीक नहीं हुआ") == "no"  # a negation wins over "ठीक"
    assert u("", "abhi bhi paani nahi aa raha") == "no"
    assert u("", "") is None and u("", "कल कौन आएगा") is None
    assert resolution_call.reason_from_words("कोई नहीं आया देखने") == "no_site_visit"
    assert resolution_call.reason_from_words("थोड़ा काम हुआ है") == "partially_resolved"
    assert resolution_call.reason_from_words("नल अब भी टूटा है") == "not_resolved"


# ----------------------------------------------------------------------------- the call
def test_resolving_rings_the_citizen_once_and_yes_closes_with_a_rating():
    assert client.delete("/dev/outbox").status_code == 200
    gid, ticket, phone = _linked()
    _resolve(gid)
    assert "verification_call" in _actions(gid)
    ring = _ring(phone)
    assert ring["ringing"] and ring["ticket_id"] == ticket

    path = _answer(phone)
    assert not _ring(phone)["ringing"]  # picked up
    sid = f"CA{uuid.uuid4().hex}"
    greet = _post(path, _form(phone, sid))
    assert "सच में हल" in greet and 'input="dtmf speech"' in greet

    action = path.replace(resolution_call.PATH, f"{resolution_call.PATH}/answer", 1)
    rated = _post(action, _form(phone, sid, SpeechResult="हाँ जी, ठीक हो गया"))
    assert _status(gid) == GrievanceStatusEnum.closed
    assert "1 से 5" in rated
    _post(path.replace(resolution_call.PATH, f"{resolution_call.PATH}/rating", 1), _form(phone, sid, Digits="5"))
    assert {"verification_call_answered", "closed", "citizen_rating"} <= set(_actions(gid))

    # One call per resolution: placing again does nothing.
    with get_session_factory()() as db:
        assert resolution_call.place(db, gid) in {"not_resolved", "already_called"}


def test_no_in_the_citizens_words_reopens_and_sahayak_stays_on_the_line():
    assert client.delete("/dev/outbox").status_code == 200
    gid, ticket, phone = _linked()
    _resolve(gid)
    path = _answer(phone)
    sid = f"CA{uuid.uuid4().hex}"
    _post(path, _form(phone, sid))
    base = resolution_call.PATH
    asked = _post(path.replace(base, f"{base}/answer", 1), _form(phone, sid, Digits="2"))
    assert "क्या काम बाकी" in asked
    done = _post(path.replace(base, f"{base}/reason", 1), _form(phone, sid, SpeechResult="कोई नहीं आया देखने, नल अभी भी खराब"))
    assert _status(gid) == GrievanceStatusEnum.reopened
    assert f"/voice/twilio/gather?t={ticket}" in done  # Sahayak keeps listening
    with get_session_factory()() as db:
        reopened = db.execute(select(AuditLog).where(AuditLog.grievance_id == gid, AuditLog.action == "reopened")).scalar_one()
        assert "AI verification call" in reopened.reason


def test_answering_proves_a_typed_in_number_and_wrong_numbers_are_refused():
    assert client.delete("/dev/outbox").status_code == 200
    gid, _, phone = _linked(verified=False)  # number typed on the web form, never proven
    _resolve(gid)
    path = _answer(phone)
    sid = f"CA{uuid.uuid4().hex}"
    other = _phone()
    assert "इस नंबर के लिए नहीं" in _post(path, _form(other, sid))
    forged = path.rsplit("k=", 1)[0] + "k=forged"
    assert "इस नंबर के लिए नहीं" in _post(forged, _form(phone, sid))
    _post(path, _form(phone, sid))
    with get_session_factory()() as db:
        assert contact_vault.get_contact(db, gid, contact_vault.normalise_indian_mobile(phone)).verified


def test_silence_is_asked_once_then_the_complaint_stays_open():
    assert client.delete("/dev/outbox").status_code == 200
    gid, _, phone = _linked()
    _resolve(gid)
    path = _answer(phone)
    sid = f"CA{uuid.uuid4().hex}"
    base = resolution_call.PATH
    again = _post(path.replace(base, f"{base}/answer", 1) + "&silent=1", _form(phone, sid))
    assert "सुनाई नहीं" in again and "retry=1" in again
    bye = _post(path.replace(base, f"{base}/answer", 1) + "&retry=1&silent=1", _form(phone, sid))
    assert "<Hangup/>" in bye and _status(gid) == GrievanceStatusEnum.resolved


def test_decline_and_no_number_and_routes_are_public(monkeypatch):
    assert client.delete("/dev/outbox").status_code == 200
    gid, _, phone = _linked()
    _resolve(gid)
    r = client.post("/dev/verification-call/answer", json={"phone": phone, "decline": True})
    assert r.status_code == 200 and r.json()["declined"]
    assert "verification_call_unanswered" in _actions(gid)
    assert client.post("/dev/verification-call/answer", json={"phone": phone}).status_code == 404

    lonely, _ = _grievance()
    _resolve(lonely)
    assert "verification_call" not in _actions(lonely)

    # The officer gate leaves the call webhooks open (Twilio has no officer key).
    from app.core.access import is_public

    assert is_public("POST", f"{resolution_call.PATH}/answer")
    assert is_public("POST", f"{resolution_call.PATH}/status")
    assert is_public("GET", "/dev/verification-call")
