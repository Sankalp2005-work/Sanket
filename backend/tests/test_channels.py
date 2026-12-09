"""Citizen channels: OTP over WhatsApp, two-way WhatsApp, status updates, phone line (IVR)."""

import hashlib
import hmac
import json
import random
import re
import uuid
from threading import Event

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import get_settings
from app.core.db import get_session_factory
from app.main import app
from app.models import AuditLog, CitizenContact, Department, Grievance, GrievanceStatusEnum, InputModeEnum
from app.services import contact_vault, messaging, otp, sms, whatsapp_bot
from app.services.phone_code import find_by_phone_code, phone_code

client = TestClient(app)


def test_simulated_status_notification_stays_in_demo_context(monkeypatch):
    monkeypatch.setenv("MESSAGING_SYNC", "false")
    get_settings.cache_clear()
    ran = Event()
    demo_values = []

    def capture(*args):
        demo_values.append(messaging.force_demo.get())
        ran.set()

    monkeypatch.setattr(messaging, "_notify", capture)
    token = messaging.force_demo.set(True)
    try:
        messaging.notify_status(17, "resolved")
        assert ran.wait(2)
        assert demo_values == [True]
    finally:
        messaging.force_demo.reset(token)
        monkeypatch.undo()
        get_settings.cache_clear()


def _phone() -> str:
    return f"9{random.randint(100000000, 999999999)}"


def _grievance(status=GrievanceStatusEnum.auto_routed) -> tuple[int, str]:
    with get_session_factory()() as db:
        dep = db.query(Department).filter(Department.code == "JAL_NIGAM").one()
        g = Grievance(
            ticket_id=f"SANKET-2026-{uuid.uuid4().hex[:6].upper()}",
            raw_text_redacted="Chinhat Lucknow ward 4 mein handpump kharab hai",
            input_mode=InputModeEnum.text,
            language="hi",
            domain="jansunwai_1076",
            department_id=dep.id,
            category="Handpump Repair",
            sla_days=3,
            status=status,
        )
        db.add(g)
        db.flush()
        db.add(AuditLog(grievance_id=g.id, action="created", actor="citizen", reason="test"))
        db.commit()
        return g.id, g.ticket_id


def test_sahayak_greeting_uses_the_requested_interface_language():
    _, ticket = _grievance()
    hindi = client.post(f"/sahayak/{ticket}/start")
    english = client.post(f"/sahayak/{ticket}/start", params={"language": "en"})
    assert hindi.status_code == english.status_code == 200
    assert hindi.json()["language"] == "hi" and hindi.json()["greeting"].startswith("नमस्ते")
    assert english.json()["language"] == "en" and english.json()["greeting"].startswith("Hello")
    assert english.json()["due_on_en"]


def _resolve(gid: int) -> None:
    r = client.post(
        f"/grievances/{gid}/resolve",
        json={"note": "Handpump at ward 4 Chinhat repaired, new washer fitted and water tested on site.",
              "acknowledge_flags": True},
    )
    assert r.status_code == 200, r.text


def _last_out(phone: str) -> str:
    thread = contact_vault.phone_hash(contact_vault.normalise_indian_mobile(phone))[:16]
    outs = [m for m in messaging.outbox(thread) if m["direction"] == "out"]
    assert outs, "nothing was sent"
    return outs[-1]["text"]


def _code_from_outbox(phone: str) -> str:
    return re.search(r"\b(\d{6})\b", _last_out(phone)).group(1)


def _wa(phone: str, text: str) -> str:
    r = client.post("/dev/whatsapp/simulate", json={"phone": phone, "text": text})
    assert r.status_code == 200, r.text
    return r.json()["reply"]


def _audit(gid: int) -> list[dict]:
    return client.get(f"/grievances/{gid}/audit").json()


@pytest.fixture
def otp_required(monkeypatch):
    monkeypatch.setenv("CITIZEN_OTP_REQUIRED", "true")
    get_settings.cache_clear()
    yield
    monkeypatch.setenv("CITIZEN_OTP_REQUIRED", "false")
    get_settings.cache_clear()


# ----------------------------------------------------------------------------- basics
def test_phone_code_round_trip_for_hex_and_numeric_tickets():
    assert phone_code("SANKET-2026-A3F9C1") == str(0xA3F9C1)
    assert phone_code("SANKET-2026-00572") == "00572"
    assert phone_code("not-a-ticket") is None
    gid, ticket = _grievance()
    with get_session_factory()() as db:
        assert find_by_phone_code(db, phone_code(ticket)).id == gid
    track = client.get(f"/track/{ticket}").json()
    assert track["phone_code"] == phone_code(ticket)


def test_indian_numbers_are_normalised_hashed_and_encrypted():
    for raw in ("+91 98765-43210", "098765 43210", "919876543210", "9876543210"):
        assert contact_vault.normalise_indian_mobile(raw) == "919876543210"
    for bad in ("12345", "5876543210", "+1 415 555 0100"):
        with pytest.raises(contact_vault.InvalidPhoneError):
            contact_vault.normalise_indian_mobile(bad)
    token = contact_vault.encrypt("919876543210")
    assert "9876543210" not in token and contact_vault.decrypt(token) == "919876543210"
    assert contact_vault.mask("919876543210") == "+91 ******3210"


# ----------------------------------------------------------------------------- OTP
def test_otp_flow_sends_on_whatsapp_verifies_and_never_logs_the_number():
    gid, ticket = _grievance()
    phone = _phone()
    r = client.post(f"/track/{ticket}/otp", json={"phone": phone, "consent": False})
    assert r.status_code == 422  # consent is required

    r = client.post(f"/track/{ticket}/otp", json={"phone": phone, "consent": True})
    assert r.status_code == 200, r.text
    assert r.json()["transport"] == "demo" and r.json()["sent_to"].endswith(phone[-4:])
    code = _code_from_outbox(phone)

    wrong = "000000" if code != "000000" else "111111"
    r = client.post(f"/track/{ticket}/otp/verify", json={"phone": phone, "code": wrong})
    assert r.status_code == 400 and "2 tries left" in r.json()["detail"]

    r = client.post(f"/track/{ticket}/otp/verify", json={"phone": phone, "code": code})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["token"] and body["updates_opt_in"] is True
    with get_session_factory()() as db:
        assert otp.check_token(body["token"], gid)
        assert not otp.check_token(body["token"], gid + 1)
        contact = db.execute(select(CitizenContact).where(CitizenContact.grievance_id == gid)).scalar_one()
        assert contact.verified and phone not in contact.phone_encrypted
    # A used code cannot be replayed.
    r = client.post(f"/track/{ticket}/otp/verify", json={"phone": phone, "code": code})
    assert r.status_code == 400
    assert all(phone not in e["reason"] for e in _audit(gid))
    assert "citizen_contact_verified" in [e["action"] for e in _audit(gid)]


def test_linked_complaints_require_current_verified_ownership():
    anchor_id, anchor_ticket = _grievance()
    linked_id, linked_ticket = _grievance(GrievanceStatusEnum.resolved)
    unverified_id, _ = _grievance()
    other_id, other_ticket = _grievance()
    phone = contact_vault.normalise_indian_mobile(_phone())
    other = contact_vault.normalise_indian_mobile(_phone())
    with get_session_factory()() as db:
        for gid, number, verified in (
            (anchor_id, phone, True), (linked_id, phone, True), (unverified_id, phone, False),
            (other_id, other, True), (other_id, phone, True),
        ):
            contact_vault.link_contact(db, db.get(Grievance, gid), number, channel="web", verified=verified, opt_in=False)

    path = f"/track/{anchor_ticket}/linked"
    phash = contact_vault.phone_hash(phone)
    for token in (None, otp.make_token(linked_id, phash), otp.make_token(anchor_id, phash, ttl=-1),
                  otp.make_token(anchor_id, contact_vault.phone_hash(other))):
        headers = {"X-Citizen-Token": token} if token else {}
        assert client.get(path, headers=headers).status_code == 401

    headers = {"X-Citizen-Token": otp.make_token(anchor_id, phash)}
    result = client.get(path, headers=headers)
    assert result.status_code == 200, result.text
    assert result.headers["cache-control"] == "private, no-store"
    assert result.json()["phone"] == contact_vault.mask(phone)
    assert [item["ticket_id"] for item in result.json()["items"]] == [linked_ticket, anchor_ticket]
    assert client.get(f"/track/{other_ticket}/linked", headers=headers).status_code == 401
    assert [item["ticket_id"] for item in client.get(path, headers=headers, params={"before": linked_id}).json()["items"]] == [anchor_ticket]


def test_otp_by_sms_on_request_and_as_fallback_when_whatsapp_fails(monkeypatch):
    # Citizen asks for SMS: the code goes out on the DLT OTP template (demo outbox here).
    _, ticket = _grievance()
    phone = _phone()
    r = client.post(f"/track/{ticket}/otp", json={"phone": phone, "consent": True, "via": "sms"})
    assert r.status_code == 200, r.text
    assert r.json()["transport"] == "sms_demo"
    text = _last_out(phone)
    assert text.startswith("[SMS]") and ticket in text
    code = _code_from_outbox(phone)
    v = client.post(f"/track/{ticket}/otp/verify", json={"phone": phone, "code": code})
    assert v.status_code == 200, v.text

    # Live WhatsApp fails (number never messaged us) and SMS is ready: same request falls back.
    monkeypatch.setattr(messaging, "whatsapp_configured", lambda: True)
    monkeypatch.setattr(sms, "sms_otp_ready", lambda: True)
    monkeypatch.setattr(messaging, "send_otp", lambda *a, **k: messaging.SendResult(False, "whatsapp_cloud", error="131047"))
    _, ticket2 = _grievance()
    phone2 = _phone()
    r = client.post(f"/track/{ticket2}/otp", json={"phone": phone2, "consent": True})
    assert r.status_code == 200, r.text
    assert r.json()["transport"] == "sms_demo"
    assert ticket2 in _last_out(phone2)
    assert client.get(f"/track/{ticket2}/channels").json()["sms_live"] is True

    # Both channels fail: a clear 502, not a silent success.
    monkeypatch.setattr(sms, "send_otp", lambda *a, **k: messaging.SendResult(False, "sms_msg91", error="gateway down"))
    _, ticket3 = _grievance()
    r = client.post(f"/track/{ticket3}/otp", json={"phone": _phone(), "consent": True})
    assert r.status_code == 502 and "gateway down" in r.json()["detail"]


def test_otp_rejects_unknown_channel():
    _, ticket = _grievance()
    r = client.post(f"/track/{ticket}/otp", json={"phone": _phone(), "consent": True, "via": "pigeon"})
    assert r.status_code == 422


def test_otp_cooldown_and_the_first_verified_number_owns_the_complaint():
    gid, ticket = _grievance()
    owner, other = _phone(), _phone()
    assert client.post(f"/track/{ticket}/otp", json={"phone": owner, "consent": True}).status_code == 200
    again = client.post(f"/track/{ticket}/otp", json={"phone": owner, "consent": True})
    assert again.status_code == 429 and again.headers.get("retry-after")
    code = _code_from_outbox(owner)
    assert client.post(f"/track/{ticket}/otp/verify", json={"phone": owner, "code": code}).status_code == 200

    r = client.post(f"/track/{ticket}/otp", json={"phone": other, "consent": True})
    assert r.status_code == 403 and owner[-4:] in r.json()["detail"]
    ch = client.get(f"/track/{ticket}/channels").json()
    assert ch["linked_number"].endswith(owner[-4:]) and ch["phone_code"] == phone_code(ticket)


def test_otp_required_gates_feedback_and_sahayak_details(otp_required):
    gid, ticket = _grievance()
    _resolve(gid)
    r = client.post(f"/track/{ticket}/feedback", json={"satisfied": True})
    assert r.status_code == 401

    r = client.post(f"/sahayak/{ticket}/turn", json={"message": "handpump ke paas naali bhi band hai, ward 4 school ke saamne"})
    assert r.status_code == 200
    assert r.json()["note_blocked"] is True and r.json()["note_added"] is False

    phone = _phone()
    client.post(f"/track/{ticket}/otp", json={"phone": phone, "consent": True})
    token = client.post(
        f"/track/{ticket}/otp/verify", json={"phone": phone, "code": _code_from_outbox(phone)}
    ).json()["token"]
    r = client.post(f"/track/{ticket}/feedback", json={"satisfied": True}, headers={"X-Citizen-Token": token})
    assert r.status_code == 200 and r.json()["status"] == "closed"
    # The citizen's own "yes" closed it, and they get the confirmation on WhatsApp.
    assert "बंद" in _last_out(phone)


# ----------------------------------------------------------------------------- WhatsApp
def test_whatsapp_link_status_update_and_close_by_reply():
    gid, ticket = _grievance()
    phone = _phone()
    assert "START" in _wa(phone, "hi")  # nothing linked yet: help text

    reply = _wa(phone, f"START {ticket}")
    assert "जुड़ गई" in reply and ticket in reply and phone_code(ticket) in reply
    assert "Jal Nigam" in _wa(phone, "STATUS")

    _resolve(gid)  # the department reports it fixed: the citizen is asked on WhatsApp
    assert "1 = हाँ" in _last_out(phone) and "washer" in _last_out(phone)

    reply = _wa(phone, "1")
    assert "बंद" in reply
    with get_session_factory()() as db:
        assert db.get(Grievance, gid).status == GrievanceStatusEnum.closed
    closed = [e for e in _audit(gid) if e["action"] == "closed"]
    assert closed and "WhatsApp" in closed[0]["reason"] and closed[0]["actor"] == "citizen"


def test_whatsapp_reopen_with_reason_menu_and_stop():
    gid, ticket = _grievance()
    phone = _phone()
    _wa(phone, f"start {phone_code(ticket)}")  # the phone code works too
    _resolve(gid)
    assert "कारण" in _wa(phone, "नहीं")
    assert "कारण" in _wa(phone, "abc")  # menu again on an invalid choice
    assert "फिर से खोली" in _wa(phone, "3")
    with get_session_factory()() as db:
        g = db.get(Grievance, gid)
        assert g.status == GrievanceStatusEnum.reopened
    assert any("No one visited" in e["reason"] for e in _audit(gid) if e["action"] == "reopened")

    _wa(phone, "STOP")
    before = len(messaging.outbox())
    _resolve(gid)  # opted out: no update is sent
    assert [m for m in messaging.outbox()[before:] if m["direction"] == "out"] == []
    assert "citizen_opted_out" in [e["action"] for e in _audit(gid)]


def test_whatsapp_code_command_and_questions_go_to_sahayak():
    gid, ticket = _grievance()
    phone = _phone()
    _wa(phone, f"START {ticket}")
    reply = _wa(phone, "CODE")
    code = re.search(r"\b(\d{6})\b", reply).group(1)
    r = client.post(f"/track/{ticket}/otp/verify", json={"phone": phone, "code": code})
    assert r.status_code == 200
    answer = _wa(phone, "kab tak theek hoga?")
    assert answer and "START" not in answer


def test_whatsapp_number_of_another_owner_cannot_take_over():
    gid, ticket = _grievance()
    owner, intruder = _phone(), _phone()
    _wa(owner, f"START {ticket}")
    assert "दूसरे नंबर" in _wa(intruder, f"START {ticket}")


def test_webhook_handshake_signature_and_dedup(monkeypatch):
    monkeypatch.setenv("WHATSAPP_VERIFY_TOKEN", "verify-me")
    monkeypatch.setenv("WHATSAPP_APP_SECRET", "app-secret")
    get_settings.cache_clear()
    try:
        ok = client.get("/whatsapp/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "verify-me",
                                                     "hub.challenge": "12345"})
        assert ok.status_code == 200 and ok.text == "12345"
        bad = client.get("/whatsapp/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "nope",
                                                      "hub.challenge": "1"})
        assert bad.status_code == 403

        phone = _phone()
        msg_id = f"wamid.{uuid.uuid4().hex}"
        payload = {"entry": [{"changes": [{"value": {"messages": [
            {"from": "91" + phone, "id": msg_id, "type": "text", "text": {"body": "hello"}}]}}]}]}
        body = json.dumps(payload).encode()
        sig = "sha256=" + hmac.new(b"app-secret", body, hashlib.sha256).hexdigest()
        assert client.post("/whatsapp/webhook", content=body).status_code == 401
        r = client.post("/whatsapp/webhook", content=body,
                        headers={"X-Hub-Signature-256": sig, "Content-Type": "application/json"})
        assert r.status_code == 200 and r.json()["received"] == 1
        assert "START" in _last_out(phone)  # the help text was sent back
        again = client.post("/whatsapp/webhook", content=body,
                            headers={"X-Hub-Signature-256": sig, "Content-Type": "application/json"})
        assert again.json()["received"] == 0  # Meta retried: answered once only
    finally:
        monkeypatch.delenv("WHATSAPP_VERIFY_TOKEN")
        monkeypatch.delenv("WHATSAPP_APP_SECRET")
        get_settings.cache_clear()


def test_cloud_api_errors_are_explained(monkeypatch):
    monkeypatch.setenv("WHATSAPP_TOKEN", "EAAG-test-token")
    monkeypatch.setenv("WHATSAPP_PHONE_NUMBER_ID", "123456")
    get_settings.cache_clear()

    class Resp:
        status_code = 400

        def json(self):
            return {"error": {"code": 131030, "message": "Recipient not in allowed list"}}

    sent = {}

    def fake_post(url, json=None, headers=None, timeout=None):
        sent.update(url=url, json=json, auth=headers["Authorization"])
        return Resp()

    monkeypatch.setattr(messaging.httpx, "post", fake_post)
    try:
        result = messaging.send_text("919876543210", "test")
        assert not result.ok and result.transport == "whatsapp_cloud" and "allowed recipients" in result.error
        assert sent["url"].endswith("/123456/messages") and sent["json"]["to"] == "919876543210"
        # Simulated conversations never reach a real phone, even with credentials set.
        marker = messaging.force_demo.set(True)
        try:
            assert messaging.send_text("919876543210", "x").transport == "demo"
        finally:
            messaging.force_demo.reset(marker)
    finally:
        monkeypatch.delenv("WHATSAPP_TOKEN")
        monkeypatch.delenv("WHATSAPP_PHONE_NUMBER_ID")
        get_settings.cache_clear()


# ----------------------------------------------------------------------------- phone line
def test_phone_line_keypad_code_then_spoken_question_then_goodbye():
    gid, ticket = _grievance()
    sid = f"CA{uuid.uuid4().hex}"
    r = client.post("/voice/twilio/incoming", data={"CallSid": sid, "From": "+1 415 555 0100"})
    assert r.status_code == 200 and 'input="dtmf"' in r.text and "फ़ोन कोड" in r.text

    r = client.post("/voice/twilio/code", data={"CallSid": sid, "Digits": "999999999"})
    assert "नहीं मिला" in r.text

    r = client.post("/voice/twilio/code", data={"CallSid": sid, "Digits": phone_code(ticket)})
    assert 'input="speech"' in r.text and "Jal Nigam" in r.text and "Polly.Aditi" in r.text

    r = client.post(f"/voice/twilio/gather?t={ticket}", data={"CallSid": sid, "SpeechResult": "kab tak theek hoga"})
    assert 'input="speech"' in r.text and "<Hangup/>" not in r.text

    r = client.post(f"/voice/twilio/gather?t={ticket}", data={"CallSid": sid, "SpeechResult": "धन्यवाद"})
    assert "<Hangup/>" in r.text
    assert "sahayak_call_started" in [e["action"] for e in _audit(gid)]


def test_phone_line_recognises_a_linked_caller():
    gid, ticket = _grievance()
    phone = _phone()
    _wa(phone, f"START {ticket}")
    r = client.post("/voice/twilio/incoming", data={"CallSid": f"CA{uuid.uuid4().hex}", "From": f"+91{phone}"})
    # A known caller can ask by voice or press 2 for a new complaint.
    assert 'input="dtmf speech"' in r.text and ticket[-6:] in r.text and "2 दबाएँ" in r.text


def test_dev_tools_are_off_without_demo_outbox(monkeypatch):
    monkeypatch.setenv("DEMO_OUTBOX", "false")
    get_settings.cache_clear()
    try:
        assert client.get("/dev/outbox").status_code == 404
        assert client.post("/dev/whatsapp/simulate", json={"phone": _phone(), "text": "hi"}).status_code == 404
    finally:
        monkeypatch.setenv("DEMO_OUTBOX", "true")
        get_settings.cache_clear()


def test_intake_receipt_has_phone_code():
    r = client.post("/grievances/text", json={"text": "Gomti Nagar Lucknow mein street light kharab hai"})
    assert r.status_code == 201
    body = r.json()
    assert body["phone_code"] == phone_code(body["ticket_id"])


@pytest.fixture(autouse=True)
def _fresh_sessions():
    whatsapp_bot.reset_sessions()
    yield


def test_call_me_places_an_outbound_twilio_call(monkeypatch):
    account = "AC" + "a" * 32
    call_sid = "CA" + "b" * 32
    officer_key = "synthetic-officer-access-key"
    for k, v in {"TWILIO_ACCOUNT_SID": account, "TWILIO_AUTH_TOKEN": "tok", "TWILIO_FROM_NUMBER": "+15005550006",
                 "PUBLIC_BASE_URL": "https://demo.example.org", "TWILIO_VALIDATE_SIGNATURE": "true",
                 "INTAKE_CALLBACK_ENABLED": "true", "INTAKE_CALLBACK_ALLOWED_NUMBERS": "9876543210",
                 "OFFICER_ACCESS_KEY": officer_key}.items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()
    sent = {}

    class Resp:
        status_code = 201
        is_success = True

        def json(self):
            return {"sid": call_sid}

    def fake_post(url, data=None, auth=None, timeout=None):
        sent.update(url=url, data=data, auth=auth)
        return Resp()

    monkeypatch.setattr(messaging.httpx, "post", fake_post)
    try:
        assert client.post("/voice/twilio/call-me", json={"phone": "98765 43210"}).status_code == 401
        r = client.post("/voice/twilio/call-me", json={"phone": "98765 43210"}, headers={"X-Officer-Key": officer_key})
        assert r.status_code == 200 and r.json()["call_sid"] == call_sid
        assert sent["data"]["To"] == "+919876543210"
        assert sent["data"]["Url"] == "https://demo.example.org/voice/twilio/incoming"
        assert sent["url"].endswith(f"/Accounts/{account}/Calls.json") and sent["auth"] == (account, "tok")
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


def test_outbound_call_recognises_the_called_citizen():
    gid, ticket = _grievance()
    phone = _phone()
    _wa(phone, f"START {ticket}")
    r = client.post("/voice/twilio/incoming", data={
        "CallSid": f"CA{uuid.uuid4().hex}", "From": "+15005550006", "To": f"+91{phone}", "Direction": "outbound-api"})
    assert 'input="dtmf speech"' in r.text and ticket[-6:] in r.text


def test_twilio_signature_is_checked_when_enabled(monkeypatch):
    import base64 as b64

    monkeypatch.setenv("TWILIO_VALIDATE_SIGNATURE", "true")
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", "tok")
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://demo.trycloudflare.com")
    get_settings.cache_clear()
    try:
        form = {"CallSid": "CA1", "From": "+14155550100"}
        assert client.post("/voice/twilio/incoming", data=form).status_code == 403
        data = "https://demo.trycloudflare.com/voice/twilio/incoming" + "".join(k + form[k] for k in sorted(form))
        sig = b64.b64encode(hmac.new(b"tok", data.encode(), hashlib.sha1).digest()).decode()
        r = client.post("/voice/twilio/incoming", data=form, headers={"X-Twilio-Signature": sig})
        assert r.status_code == 200
    finally:
        monkeypatch.setenv("TWILIO_VALIDATE_SIGNATURE", "false")
        get_settings.cache_clear()
