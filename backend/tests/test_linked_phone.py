"""Linked phone (httpSMS): two-way SMS, missed-call answers, webhook authentication."""

import json
import random
import time
import uuid

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.db import get_session_factory
from app.main import app
from app.models import AuditLog, CitizenContact, Department, Grievance, GrievanceStatusEnum, InputModeEnum
from app.services import contact_vault, linked_phone, messaging, sms, whatsapp_bot
from app.services.phone_code import phone_code

client = TestClient(app)
KEY = "test-signing-key-0123456789"


def _phone() -> str:
    return f"9{random.randint(100000000, 999999999)}"


def _grievance() -> tuple[int, str]:
    with get_session_factory()() as db:
        dep = db.query(Department).filter(Department.code == "JAL_NIGAM").one()
        g = Grievance(
            ticket_id=f"SANKET-2026-{uuid.uuid4().hex[:6].upper()}",
            raw_text_redacted="Chinhat Lucknow ward 4 mein handpump kharab hai",
            input_mode=InputModeEnum.text, language="hi", domain="jansunwai_1076",
            department_id=dep.id, category="Handpump Repair", sla_days=3,
            status=GrievanceStatusEnum.auto_routed,
        )
        db.add(g)
        db.flush()
        db.add(AuditLog(grievance_id=g.id, action="created", actor="citizen", reason="test"))
        db.commit()
        return g.id, g.ticket_id


def _sms(phone: str, text: str) -> str:
    r = client.post("/dev/sms/simulate", json={"phone": phone, "text": text})
    assert r.status_code == 200, r.text
    return r.json()["reply"]


def _outs(phone: str) -> list[dict]:
    thread = contact_vault.phone_hash(contact_vault.normalise_indian_mobile(phone))[:16]
    return [m for m in messaging.outbox(thread) if m["direction"] == "out"]


@pytest.fixture(autouse=True)
def _fresh():
    linked_phone.reset_state()
    whatsapp_bot.reset_sessions()
    sms.reset_daily_caps()
    yield


@pytest.fixture
def signed(monkeypatch):
    monkeypatch.setenv("HTTPSMS_WEBHOOK_SIGNING_KEY", KEY)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _event(kind: str, sender: str, content: str | None = None, owner: str = "+919000000001") -> dict:
    data = {"contact": f"+91{sender}", "owner": owner, "sim": "SIM1",
            "timestamp": "2026-12-09T10:00:00+05:30"}
    if content is not None:
        data["content"] = content
    return {"specversion": "1.0", "id": str(uuid.uuid4()), "type": kind,
            "source": "/v1/messages", "datacontenttype": "application/json", "data": data}


def _auth(claims: dict | None = None, key: str = KEY) -> dict:
    claims = claims or {"iss": "api.httpsms.com", "iat": int(time.time()), "exp": int(time.time()) + 600}
    return {"Authorization": f"Bearer {linked_phone.sign_jwt(claims, key)}"}


# ----------------------------------------------------------------------------- webhook auth
def test_jwt_is_verified_with_the_signing_key():
    token = linked_phone.sign_jwt({"exp": time.time() + 60}, KEY)
    assert linked_phone.verify_jwt(f"Bearer {token}", KEY)["exp"] > 0
    for bad_key, header in ((KEY, "Bearer abc"), ("other-key", f"Bearer {token}"), ("", f"Bearer {token}")):
        with pytest.raises(linked_phone.WebhookAuthError):
            linked_phone.verify_jwt(header, bad_key)
    expired = linked_phone.sign_jwt({"exp": time.time() - 3600}, KEY)
    with pytest.raises(linked_phone.WebhookAuthError):
        linked_phone.verify_jwt(f"Bearer {expired}", KEY)


def test_webhook_refuses_unsigned_and_forged_events(signed):
    body = _event("message.phone.received", _phone(), "STATUS")
    assert client.post("/sms/httpsms/webhook", json=body).status_code == 401
    assert client.post("/sms/httpsms/webhook", json=body, headers=_auth(key="forged-key-0000000")).status_code == 401


def test_webhook_without_a_configured_key_is_closed():
    body = _event("message.phone.received", _phone(), "STATUS")
    assert client.post("/sms/httpsms/webhook", json=body, headers=_auth()).status_code == 401


def test_signed_sms_is_answered_once_by_sms(signed):
    phone = _phone()
    body = _event("message.phone.received", phone, "hello")
    first = client.post("/sms/httpsms/webhook", json=body, headers=_auth())
    assert first.status_code == 200 and first.json()["handled"] == "queued"
    again = client.post("/sms/httpsms/webhook", content=json.dumps(body), headers=_auth())
    assert again.json()["handled"] == "duplicate"
    outs = _outs(phone)
    assert len(outs) == 1 and outs[0]["text"].startswith("[SMS]") and "START" in outs[0]["text"]


def test_events_for_another_phone_on_the_account_are_ignored(signed, monkeypatch):
    monkeypatch.setenv("HTTPSMS_FROM", "+919000000001")
    get_settings.cache_clear()
    phone = _phone()
    r = client.post("/sms/httpsms/webhook", json=_event("message.call.missed", phone, owner="+918888888888"),
                    headers=_auth())
    assert r.json()["handled"] == "noted" and _outs(phone) == []


# ----------------------------------------------------------------------------- two-way SMS
def test_file_a_complaint_by_sms_then_status_and_confirm():
    phone = _phone()
    reply = _sms(phone, "Chinhat Lucknow ward 7 mein handpump teen din se kharab hai")
    assert "1 = दर्ज करें" in reply
    receipt = _sms(phone, "1")
    assert "दर्ज हो गई" in receipt
    with get_session_factory()() as db:
        contact = db.query(CitizenContact).filter(
            CitizenContact.phone_hash == contact_vault.phone_hash("91" + phone)).one()
        assert contact.channel == "sms" and contact.verified
        g = db.get(Grievance, contact.grievance_id)
        created = db.query(AuditLog).filter(AuditLog.grievance_id == g.id, AuditLog.action == "created").one()
        assert "sms" in created.reason.lower()
    assert all(m["transport"] == "sms_demo" for m in _outs(phone))


def test_sms_reply_is_cut_to_the_sms_limit(monkeypatch):
    monkeypatch.setenv("SMS_REPLY_MAX_CHARS", "100")
    get_settings.cache_clear()
    try:
        phone = _phone()
        sms.send_plain("91" + phone, "क" * 400)
        assert len(_outs(phone)[-1]["text"]) <= len("[SMS] ") + 100
    finally:
        monkeypatch.delenv("SMS_REPLY_MAX_CHARS")
        get_settings.cache_clear()


def test_sms_linked_citizen_gets_status_updates_by_sms_only():
    gid, ticket = _grievance()
    phone = _phone()
    assert "जुड़ गई" in _sms(phone, f"START {phone_code(ticket)}")
    before = len(_outs(phone))
    r = client.post(f"/grievances/{gid}/resolve", json={
        "note": "Handpump at ward 4 Chinhat repaired, new washer fitted and water tested on site.",
        "acknowledge_flags": True})
    assert r.status_code == 200, r.text
    new = _outs(phone)[before:]
    assert new and all(m["text"].startswith("[SMS]") for m in new)
    assert "फिर से खोली" not in _sms(phone, "1")
    with get_session_factory()() as db:
        assert db.get(Grievance, gid).status == GrievanceStatusEnum.closed
    closed = [e for e in client.get(f"/grievances/{gid}/audit").json() if e["action"] == "closed"]
    assert closed and "SMS" in closed[0]["reason"]


# ----------------------------------------------------------------------------- missed calls
def test_missed_call_from_unknown_number_explains_how_to_file():
    phone = _phone()
    r = client.post("/dev/missed-call/simulate", json={"phone": phone})
    assert r.json()["outcome"] == "sms"
    assert "SMS में लिखें" in _outs(phone)[-1]["text"]


def test_missed_call_from_a_linked_number_gets_status_and_cooldown():
    gid, ticket = _grievance()
    phone = _phone()
    _sms(phone, f"START {ticket}")
    r = client.post("/dev/missed-call/simulate", json={"phone": phone})
    assert r.json()["outcome"] == "sms" and ticket in _outs(phone)[-1]["text"]
    again = client.post("/dev/missed-call/simulate", json={"phone": phone})
    assert again.json()["outcome"] == "cooldown"


def test_missed_call_rings_back_with_the_keypad_menu_when_twilio_can(monkeypatch):
    phone = _phone()
    for name, value in {"TWILIO_ACCOUNT_SID": "AC" + "a" * 32, "TWILIO_AUTH_TOKEN": "real-token-value",
                        "TWILIO_FROM_NUMBER": "+15550100", "PUBLIC_BASE_URL": "https://api.example.in",
                        "INTAKE_CALLBACK_ALLOWED_NUMBERS": phone}.items():
        monkeypatch.setenv(name, value)
    get_settings.cache_clear()
    calls = []
    monkeypatch.setattr(messaging, "place_call",
                        lambda p, purpose, *a, **k: calls.append((p, purpose)) or messaging.SendResult(True, "twilio_voice", "CA1"))
    try:
        with get_session_factory()() as db:
            assert linked_phone.handle_missed_call(db, phone) == "callback"
            assert calls == [("91" + phone, "Missed-call callback: keypad menu")]
            other = _phone()  # not on the trial's verified list: answered by SMS instead
            assert linked_phone.handle_missed_call(db, other) == "sms"
    finally:
        get_settings.cache_clear()


# ----------------------------------------------------------------------------- sending
def test_linked_phone_sends_through_httpsms_with_a_daily_cap(monkeypatch):
    for name, value in {"SMS_PROVIDER": "httpsms", "HTTPSMS_API_KEY": "real-api-key",
                        "HTTPSMS_FROM": "+919000000001", "SMS_DAILY_CAP_PER_NUMBER": "2"}.items():
        monkeypatch.setenv(name, value)
    get_settings.cache_clear()
    sent = []

    class Resp:
        status_code = 200

        @staticmethod
        def json():
            return {"data": {"id": "msg-1"}}

    def fake_post(url, json=None, headers=None, timeout=None):
        sent.append((url, json, headers))
        return Resp()

    monkeypatch.setattr(sms.httpx, "post", fake_post)
    try:
        assert sms.sms_configured() and sms.sms_otp_ready()
        phone = "91" + _phone()
        assert sms.send_otp(phone, "SANKET-2026-ABCDEF", "123456").ok
        assert sms.send_plain(phone, "नमस्ते").ok
        capped = sms.send_plain(phone, "third")
        assert not capped.ok and "cap" in capped.error
        url, body, headers = sent[0]
        assert url.endswith("/v1/messages/send") and headers["x-api-key"] == "real-api-key"
        assert body["from"] == "+919000000001" and body["to"] == f"+{phone}" and "123456" in body["content"]
        assert len(sent) == 2
    finally:
        get_settings.cache_clear()


def test_status_endpoint_shows_only_the_public_number(monkeypatch):
    assert client.get("/sms/linked-phone").json()["live"] is False
    for name, value in {"SMS_PROVIDER": "httpsms", "HTTPSMS_API_KEY": "real-api-key",
                        "HTTPSMS_FROM": "+919000000001"}.items():
        monkeypatch.setenv(name, value)
    get_settings.cache_clear()
    try:
        body = client.get("/sms/linked-phone").json()
        assert body["live"] is True and body["number"] == "+919000000001"
        assert "real-api-key" not in json.dumps(body)
    finally:
        get_settings.cache_clear()


def test_linked_phone_and_liveness_stay_public_behind_the_officer_gate(monkeypatch, signed):
    """A hosted server sets OFFICER_ACCESS_KEY: the gate must not block provider webhooks or
    the platform health check (CI caught /health/live answering 401)."""
    monkeypatch.setenv("OFFICER_ACCESS_KEY", "officer-key-for-this-test-123456")
    get_settings.cache_clear()
    try:
        assert client.get("/health/live").status_code == 200
        assert client.get("/sms/linked-phone").status_code == 200
        r = client.post("/sms/httpsms/webhook", json=_event("phone.heartbeat.online", _phone()), headers=_auth())
        assert r.status_code == 200, r.text
        assert client.get("/grievances").status_code == 401  # officer routes still closed
    finally:
        get_settings.cache_clear()
