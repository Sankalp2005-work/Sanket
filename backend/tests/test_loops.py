"""End-to-end loops: file from any channel, track, escalate, remind, and close only on the citizen's word.

Covers docs/END_TO_END_LOOPS.md: phone (IVR) registration and keypad confirmation,
WhatsApp registration, a number given at filing (web / CSC helper), and the loop
watchdog (deadline escalation, repeat-reopen escalation, reminders, helpline callback).
"""

import uuid

from sqlalchemy import select

from app.core.db import get_session_factory
from app.models import AuditLog, CitizenContact, Grievance, GrievanceStatusEnum, InputModeEnum
from app.services import contact_vault, messaging, whatsapp_bot
from app.services.phone_code import phone_code
from tests.test_channels import _audit, _grievance, _last_out, _phone, _resolve, _wa, client


def _sid() -> str:
    return f"CA{uuid.uuid4().hex}"


def _by_ticket(ticket: str) -> Grievance:
    with get_session_factory()() as db:
        g = db.execute(select(Grievance).where(Grievance.ticket_id == ticket)).scalar_one()
        db.expunge(g)
        return g


def _contacts(gid: int) -> list[CitizenContact]:
    with get_session_factory()() as db:
        rows = list(db.execute(select(CitizenContact).where(CitizenContact.grievance_id == gid)).scalars())
        for r in rows:
            db.expunge(r)
        return rows


def _actions(gid: int) -> list[str]:
    return [e["action"] for e in _audit(gid)]


def _sweep(ticket: str, days: float) -> dict:
    r = client.post(f"/ops/loop-sweep?simulate_days={days}&ticket={ticket}")
    assert r.status_code == 200, r.text
    return r.json()


def _outs(phone: str) -> list[dict]:
    thread = contact_vault.phone_hash(contact_vault.normalise_indian_mobile(phone))[:16]
    return [m for m in messaging.outbox(thread) if m["direction"] == "out"]


# ----------------------------------------------------------------------------- WhatsApp
def test_whatsapp_unlinked_number_files_a_complaint_and_owns_it():
    whatsapp_bot.reset_sessions()
    phone = _phone()
    reply = _wa(phone, "Hamare gaon mein 10 din se bijli nahi aa rahi, transformer jal gaya hai")
    assert "कहाँ" in reply  # no place named: ask for it first
    reply = _wa(phone, "Gaon Rampur, block Chinhat, zila Lucknow")
    assert "1 = दर्ज करें" in reply and "Lucknow" in reply
    reply = _wa(phone, "1")
    assert "SANKET-" in reply and "फ़ोन कोड" in reply
    ticket = next(w for w in reply.split() if w.startswith("SANKET-")).strip(".,")
    g = _by_ticket(ticket)
    assert phone_code(ticket) in reply
    contacts = _contacts(g.id)
    assert len(contacts) == 1 and contacts[0].verified and contacts[0].channel == "whatsapp"
    assert "Grievance filed via WhatsApp chat" in [e["reason"] for e in _audit(g.id)][0]
    # The new complaint is now the sender's: STATUS answers for it.
    assert ticket in _wa(phone, "status")


def test_whatsapp_linked_user_sends_new_and_can_cancel():
    whatsapp_bot.reset_sessions()
    gid, ticket = _grievance()
    phone = _phone()
    _wa(phone, f"START {ticket}")
    assert "अपनी समस्या लिखिए" in _wa(phone, "NEW")
    reply = _wa(phone, "Lucknow ke Aliganj mein sadak par bada gaddha hai, roz accident hote hain")
    assert "1 = दर्ज करें" in reply
    assert "Cancelled" in _wa(phone, "0")
    # Nothing new was filed for this number.
    with get_session_factory()() as db:
        n = len(contact_vault.contacts_for_phone(db, contact_vault.normalise_indian_mobile(phone)))
    assert n == 1


def test_whatsapp_safety_complaint_gets_112_advice_before_filing():
    whatsapp_bot.reset_sessions()
    phone = _phone()
    reply = _wa(phone, "Lucknow Chinhat mein padosi ne maarpeet ki aur jaan se maarne ki dhamki di hai")
    assert "112" in reply and "1 = दर्ज करें" in reply


# ----------------------------------------------------------------------------- phone line
def test_phone_caller_registers_a_complaint_by_voice():
    phone = _phone()
    sid = _sid()
    r = client.post("/voice/twilio/incoming", data={"CallSid": sid, "From": f"+91{phone}"})
    assert "नई शिकायत" in r.text and "/voice/twilio/new" in r.text  # silence also starts a complaint
    r = client.post("/voice/twilio/code", data={"CallSid": sid, "Digits": "1"})
    assert 'input="speech"' in r.text and "/voice/twilio/new/describe" in r.text
    r = client.post("/voice/twilio/new/describe", data={
        "CallSid": sid, "SpeechResult": "लखनऊ के चिनहट ब्लॉक में हैंडपंप दो हफ्ते से खराब है", "Confidence": "0.82"})
    assert "1 दबाएँ" in r.text and "हैंडपंप" in r.text
    r = client.post("/voice/twilio/new/confirm", data={"CallSid": sid, "Digits": "1", "From": f"+91{phone}"})
    assert "दर्ज हो गई" in r.text and "<Hangup/>" in r.text

    with get_session_factory()() as db:
        contact = contact_vault.contacts_for_phone(db, contact_vault.normalise_indian_mobile(phone))[0]
        g = db.get(Grievance, contact.grievance_id)
        assert g.input_mode == InputModeEnum.voice and g.transcription_confidence == 0.82
        assert contact.verified and contact.channel == "phone"
        code = phone_code(g.ticket_id)
    assert " ".join(code) in r.text  # phone code read digit by digit
    assert g.ticket_id in _last_out(phone)  # WhatsApp receipt as well
    # A Twilio retry of the same webhook does not file twice.
    again = client.post("/voice/twilio/new/confirm", data={"CallSid": sid, "Digits": "1", "From": f"+91{phone}"})
    assert " ".join(code) in again.text
    with get_session_factory()() as db:
        assert len(contact_vault.contacts_for_phone(db, contact_vault.normalise_indian_mobile(phone))) == 1


def test_phone_registration_asks_for_place_and_keeps_unconfirmed_calls():
    phone = _phone()
    sid = _sid()
    client.post("/voice/twilio/new", data={"CallSid": sid})
    r = client.post("/voice/twilio/new/describe", data={"CallSid": sid, "SpeechResult": "हमारे यहाँ नाली बहुत दिनों से जाम है"})
    assert "जगह" in r.text and "/voice/twilio/new/place" in r.text
    r = client.post("/voice/twilio/new/place", data={"CallSid": sid, "SpeechResult": "मोहल्ला अलीगंज लखनऊ"})
    assert "अलीगंज" in r.text
    # Caller hangs on without pressing anything: filed anyway, flagged for the officer.
    r = client.post("/voice/twilio/new/confirm?auto=1", data={"CallSid": sid, "From": f"+91{phone}"})
    assert "दर्ज हो गई" in r.text
    with get_session_factory()() as db:
        gid = contact_vault.contacts_for_phone(db, contact_vault.normalise_indian_mobile(phone))[0].grievance_id
    assert "phone_registration_unconfirmed" in _actions(gid)


def test_phone_registration_gives_up_politely_after_silence():
    sid = _sid()
    client.post("/voice/twilio/new", data={"CallSid": sid})
    for _ in range(2):
        r = client.post("/voice/twilio/new/describe", data={"CallSid": sid, "SpeechResult": ""})
        assert "सुनाई नहीं दिया" in r.text
    r = client.post("/voice/twilio/new/describe", data={"CallSid": sid, "SpeechResult": ""})
    assert "1076" in r.text and "<Hangup/>" in r.text


def test_keypad_confirms_a_fix_and_closes_only_for_the_owner():
    gid, ticket = _grievance()
    phone = _phone()
    _wa(phone, f"START {ticket}")
    _resolve(gid)
    sid = _sid()
    r = client.post("/voice/twilio/incoming", data={"CallSid": sid, "From": f"+91{phone}"})
    assert "हल हो गई है तो 1" in r.text and f"/voice/twilio/feedback?t={ticket}" in r.text

    # A different number cannot confirm, even with the right ticket.
    other = _phone()
    r = client.post(f"/voice/twilio/feedback?t={ticket}", data={"CallSid": _sid(), "From": f"+91{other}", "Digits": "1"})
    assert "केवल शिकायत से जुड़े" in r.text
    assert _by_ticket(ticket).status == GrievanceStatusEnum.resolved

    r = client.post(f"/voice/twilio/feedback?t={ticket}", data={"CallSid": sid, "From": f"+91{phone}", "Digits": "1"})
    assert "बंद कर दी गई" in r.text
    assert _by_ticket(ticket).status == GrievanceStatusEnum.closed
    closed = [e for e in _audit(gid) if e["action"] == "closed"][-1]
    assert closed["actor"] == "citizen" and "phone keypad" in closed["reason"]


def test_keypad_not_fixed_reopens_with_reason():
    gid, ticket = _grievance()
    phone = _phone()
    _wa(phone, f"START {ticket}")
    _resolve(gid)
    sid = _sid()
    r = client.post(f"/voice/twilio/feedback?t={ticket}", data={"CallSid": sid, "From": f"+91{phone}", "Digits": "2"})
    assert "कारण चुनें" in r.text
    r = client.post(f"/voice/twilio/feedback/reason?t={ticket}", data={"CallSid": sid, "From": f"+91{phone}", "Digits": "3"})
    assert "फिर से खोल दी गई" in r.text
    assert _by_ticket(ticket).status == GrievanceStatusEnum.reopened
    assert "No one visited the site" in [e for e in _audit(gid) if e["action"] == "reopened"][-1]["reason"]


# ----------------------------------------------------------------------------- web / CSC number
def test_number_given_at_filing_gets_a_receipt_and_claims_the_complaint():
    phone = _phone()
    r = client.post("/grievances/text", json={
        "text": "Lucknow Chinhat ward 4 mein 5 din se kooda nahi utha",
        "contact_phone": f"+91 {phone[:5]} {phone[5:]}", "contact_consent": True, "assisted": True})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["contact_linked"].endswith(phone[-4:])
    wa_receipt = [m["text"] for m in _outs(phone) if not m["text"].startswith("[SMS]")][-1]
    assert body["ticket_id"] in wa_receipt and f"START {body['ticket_id']}" in wa_receipt
    assert any(m["text"].startswith("[SMS]") and body["ticket_id"] in m["text"] for m in _outs(phone))  # DLT SMS too
    contact = _contacts(body["grievance_id"])[0]
    assert contact.channel == "csc" and not contact.verified
    assert phone not in body["redacted_text"]

    # Another number cannot take the complaint over before the citizen verifies.
    other = _phone()
    assert "दूसरे नंबर" in _wa(other, f"START {body['ticket_id']}")
    r = client.post(f"/track/{body['ticket_id']}/otp", json={"phone": other, "consent": True})
    assert r.status_code == 403
    # The citizen's own number links and becomes verified.
    assert "जुड़ गई" in _wa(phone, f"START {body['ticket_id']}")
    assert _contacts(body["grievance_id"])[0].verified


def test_number_without_consent_is_refused():
    r = client.post("/grievances/text", json={
        "text": "Lucknow Chinhat ward 4 mein 5 din se kooda nahi utha", "contact_phone": _phone()})
    assert r.status_code == 422
    r = client.post("/grievances/text", json={
        "text": "Lucknow Chinhat ward 4 mein 5 din se kooda nahi utha", "contact_phone": "12345", "contact_consent": True})
    assert r.status_code == 422


def test_call_from_number_given_at_filing_verifies_it():
    phone = _phone()
    r = client.post("/grievances/text", json={
        "text": "Lucknow Chinhat ward 4 mein 5 din se kooda nahi utha", "contact_phone": phone, "contact_consent": True})
    ticket = r.json()["ticket_id"]
    r = client.post("/voice/twilio/incoming", data={"CallSid": _sid(), "From": f"+91{phone}"})
    assert ticket[-6:] in r.text
    assert _contacts(_by_ticket(ticket).id)[0].verified


# ----------------------------------------------------------------------------- watchdog
def test_overdue_complaint_escalates_one_level_per_sla_period_and_is_idempotent():
    gid, ticket = _grievance()  # SLA 3 days
    assert _sweep(ticket, 1)["escalated"] == []
    report = _sweep(ticket, 3.5)
    assert [e["level"] for e in report["escalated"]] == ["L2"]
    assert _sweep(ticket, 3.5)["escalated"] == []  # same moment, nothing new
    report = _sweep(ticket, 9.5)  # two more periods
    assert [e["level"] for e in report["escalated"]] == ["L3", "L4"]
    assert _sweep(ticket, 40)["escalated"] == []  # L4 is the top
    track = client.get(f"/track/{ticket}").json()
    assert track["escalation_level"] == 3 and track["status"] == "auto_routed"
    assert "escalated" in [e["event"] for e in track["timeline"]]
    assert all(e["actor"] == "loop_watchdog" for e in _audit(gid) if e["action"] == "escalated")


def test_escalation_notifies_the_citizen():
    gid, ticket = _grievance()
    phone = _phone()
    _wa(phone, f"START {ticket}")
    _sweep(ticket, 4)
    assert "L2" in _last_out(phone) and ticket in _last_out(phone)


def test_second_reopen_escalates_at_once():
    gid, ticket = _grievance()
    phone = _phone()
    _wa(phone, f"START {ticket}")
    for _ in range(2):
        _resolve(gid)
        _wa(phone, "2")
        _wa(phone, "1")
    assert _by_ticket(ticket).status == GrievanceStatusEnum.reopened
    escalations = [e for e in _audit(gid) if e["action"] == "escalated"]
    assert len(escalations) == 1 and "reopened twice" in escalations[0]["reason"]


def test_silent_citizen_is_reminded_then_called_back_and_never_auto_closed():
    gid, ticket = _grievance()
    phone = _phone()
    _wa(phone, f"START {ticket}")
    _resolve(gid)
    assert _sweep(ticket, 1)["reminders"] == []
    r = _sweep(ticket, 2.5)
    assert r["reminders"][0]["reminder"] == 1 and r["reminders"][0]["whatsapp"] == 1
    assert "याद दिला" in _last_out(phone)
    assert _sweep(ticket, 2.5)["reminders"] == []
    assert _sweep(ticket, 4.5)["reminders"][0]["reminder"] == 2
    r = _sweep(ticket, 8)
    assert r["callbacks"] and r["callbacks"][0]["ticket_id"] == ticket
    assert _sweep(ticket, 30)["callbacks"] == []
    assert _by_ticket(ticket).status == GrievanceStatusEnum.resolved  # still waiting for the citizen
    health = client.get("/ops/loop-health").json()
    assert any(c["ticket_id"] == ticket for c in health["callback_list"])
    # The citizen answers at last: only now does it close.
    _wa(phone, "1")
    assert _by_ticket(ticket).status == GrievanceStatusEnum.closed


def test_phone_registrant_gets_a_voice_call_reminder():
    phone = _phone()
    sid = _sid()
    client.post("/voice/twilio/new", data={"CallSid": sid})
    client.post("/voice/twilio/new/describe", data={"CallSid": sid, "SpeechResult": "लखनऊ चिनहट में हैंडपंप खराब है कई दिन से"})
    client.post("/voice/twilio/new/confirm", data={"CallSid": sid, "Digits": "1", "From": f"+91{phone}"})
    with get_session_factory()() as db:
        gid = contact_vault.contacts_for_phone(db, contact_vault.normalise_indian_mobile(phone))[0].grievance_id
        g = db.get(Grievance, gid)
        g.status = GrievanceStatusEnum.auto_routed
        g.sla_days = 3
        db.commit()
        ticket = g.ticket_id
    _resolve(gid)
    r = _sweep(ticket, 2.5)
    assert r["reminders"][0]["calls"] == 1
    assert any(m["text"].startswith("[voice call]") for m in _outs(phone))


def test_unreachable_citizen_goes_straight_to_callback_list():
    gid, ticket = _grievance()
    _resolve(gid)
    r = _sweep(ticket, 2.5)
    assert r["callbacks"] and "no reachable number" in r["callbacks"][0]["why"]


def test_loop_health_reports_by_channel():
    gid, ticket = _grievance()
    _sweep(ticket, 4)
    health = client.get("/ops/loop-health?simulate_days=4").json()
    t = health["totals"]
    assert t["filed"] >= 1 and t["overdue"] >= 1 and t["escalated_open"] >= 1
    assert "web_no_number" in health["by_channel"]
    assert health["escalation_levels"]["L2 district nodal officer"] >= 1
    assert health["overdue_list"] and health["overdue_list"][0]["days_overdue"] >= 1


def test_watchdog_never_closes_anything():
    """No watchdog audit entry is ever a closing action (the AST test guards the code path)."""
    with get_session_factory()() as db:
        actions = set(db.execute(select(AuditLog.action).where(AuditLog.actor == "loop_watchdog")).scalars())
    assert actions and "closed" not in actions


def test_helpline_agent_finds_a_complaint_by_ticket_or_phone_code():
    gid, ticket = _grievance()
    for q in (ticket, ticket.lower(), phone_code(ticket)):
        rows = client.get("/grievances", params={"ticket": q}).json()["items"]
        assert [r["id"] for r in rows] == [gid], q
    assert client.get("/grievances", params={"ticket": "SANKET-2026-ZZZZZZ"}).json()["items"] == []


def test_filing_source_is_recorded_and_counted():
    from fastapi.testclient import TestClient

    from app.main import app

    c = TestClient(app)
    before = c.get("/ops/loop-health").json()["by_source"].get("qr", 0)
    r = c.post("/grievances/text", json={"text": "Lucknow ward 12: nali band hai, paani sadak par bhar gaya hai", "source": "qr"})
    assert r.status_code == 201, r.text
    audit = c.get(f"/grievances/{r.json()['grievance_id']}/audit").json()
    assert any(a["action"] == "filing_source" and a["reason"] == "source=qr" for a in audit)
    assert c.get("/ops/loop-health").json()["by_source"]["qr"] == before + 1
    assert c.post("/grievances/text", json={"text": "Agra ward 3 mein bijli nahi hai do din se", "source": "spam"}).status_code == 422
    vr = c.post(
        "/grievances/voice-transcript",
        json={"transcript": "Lucknow ward 4 mein bijli ka khambha gir gaya hai", "source": "pwa"},
    )
    assert vr.status_code == 201, vr.text
    v_audit = c.get(f"/grievances/{vr.json()['grievance_id']}/audit").json()
    assert any(a["action"] == "filing_source" and a["reason"] == "source=pwa" for a in v_audit)
