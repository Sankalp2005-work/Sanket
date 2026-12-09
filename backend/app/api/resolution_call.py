"""Webhooks for the verification call SANKET places when an officer marks a complaint resolved.

Twilio (or the browser phone at /demo/phone) fetches these steps. Every step re-checks the
signed token in the URL and that the answering number is the complaint's number, so a forged
or forwarded request cannot close someone else's complaint.

    /voice/twilio/resolution-check          greeting + "is it really fixed?" (keypad or voice)
    /voice/twilio/resolution-check/answer   yes -> closed, rating; no -> what is left; 3 -> Sahayak
    /voice/twilio/resolution-check/reason   the citizen's own words -> reopened (+ escalation)
    /voice/twilio/resolution-check/rating   1-5 keypad rating of the work
    /voice/twilio/resolution-check/status   Twilio call status (no answer, busy...)
    /dev/verification-call                  demo: is a call ringing for this number?
    /dev/verification-call/answer           demo: pick it up (or decline)
"""

from __future__ import annotations

from typing import Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.voice import _call, _caller_phone, _form, _gather_key, _gather_speech, _redirect, _say, _twiml, _answer
from app.core.config import get_settings
from app.core.db import get_db
from app.models import AuditLog, CitizenContact, Grievance
from app.models.grievance import GrievanceStatusEnum
from app.services import contact_vault, registration, resolution_call, sahayak
from app.services.phone_code import phone_code

router = APIRouter(tags=["voice"])

P = resolution_call.PATH
BYE = "धन्यवाद। संकेत से बात करने के लिए आपका शुक्रिया।"


def _q(g: int, c: int) -> str:
    return resolution_call.query(g, c)


def _check(db: Session, form: dict[str, str], g: int, c: int, k: str) -> Optional[tuple[Grievance, CitizenContact]]:
    if not resolution_call.check_token(g, c, k):
        return None
    grievance = db.get(Grievance, g)
    contact = db.get(CitizenContact, c)
    if grievance is None or contact is None or contact.grievance_id != g:
        return None
    phone = _caller_phone(form)
    if not phone or contact_vault.phone_hash(phone) != contact.phone_hash:
        return None
    return grievance, contact


def _wrong_number() -> Response:
    return _twiml(_say("क्षमा करें, यह कॉल इस नंबर के लिए नहीं थी। धन्यवाद।"), "<Hangup/>")


def _awaiting(db: Session, grievance: Grievance) -> bool:
    if grievance.status != GrievanceStatusEnum.resolved:
        return False
    latest = resolution_call._latest_resolution(db, grievance.id)
    return latest is not None and latest.citizen_satisfied is None


def _question(g: int, c: int, lead: str = "") -> Response:
    action = f"{P}/answer?{_q(g, c)}"
    return _twiml(
        _gather_key(
            action,
            lead + "क्या आपकी समस्या सच में हल हो गई है? हाँ या नहीं बोलिए। "
            "या हल हो गई हो तो 1 दबाएँ, नहीं हुई तो 2 दबाएँ। कुछ पूछना हो तो 3 दबाएँ।",
            speech=True,
        ),
        _redirect(f"{action}&silent=1"),
    )


@router.post(P)
async def greet(request: Request, g: int, c: int, k: str = "", db: Session = Depends(get_db)) -> Response:
    form = await _form(request)
    checked = _check(db, form, g, c, k)
    if checked is None:
        return _wrong_number()
    grievance, contact = checked
    if not _awaiting(db, grievance):
        return _twiml(_say("नमस्ते। आपकी शिकायत पर आपका जवाब पहले ही दर्ज हो चुका है। " + BYE), "<Hangup/>")
    phone = _caller_phone(form)
    if phone and not contact.verified:
        # Answering a call to this number proves the citizen holds it.
        contact_vault.link_contact(db, grievance, phone, channel=contact.channel, verified=True, opt_in=True)
    db.add(AuditLog(grievance_id=grievance.id, action="verification_call_answered", actor="citizen",
                    reason="Citizen picked up SANKET's verification call."))
    db.commit()
    _call(form.get("CallSid", "")).update(ticket=grievance.ticket_id, linked=True)
    facts = sahayak.ticket_facts(db, grievance)
    dept = facts.get("department_name") or "विभाग"
    days = resolution_call.days_taken(grievance)
    when = "आज ही" if days == 0 else f"{days} दिन में"
    # The numeric phone code from the receipt is easier to recognise by ear than the ticket's letters.
    last = registration.spoken_code(phone_code(grievance.ticket_id)[-4:])
    lead = (
        "नमस्ते, मैं संकेत, उत्तर प्रदेश शिकायत सहायता से बोल रही हूँ। "
        f"आपकी शिकायत, जिसके फ़ोन कोड के आख़िरी अंक {last} हैं, उस पर {dept} ने {when} काम पूरा होना बताया है। "
        "जब तक आप हाँ नहीं कहेंगे, शिकायत बंद नहीं होगी। "
    )
    return _question(g, c, lead)


@router.post(f"{P}/answer")
async def answer(request: Request, g: int, c: int, k: str = "", silent: int = 0, retry: int = 0,
                 db: Session = Depends(get_db)) -> Response:
    form = await _form(request)
    checked = _check(db, form, g, c, k)
    if checked is None:
        return _wrong_number()
    grievance, _contact = checked
    if not _awaiting(db, grievance):
        return _twiml(_say("आपका जवाब पहले ही दर्ज हो चुका है। " + BYE), "<Hangup/>")
    speech = (form.get("SpeechResult") or "").strip()
    verdict = resolution_call.understand(form.get("Digits", ""), speech)
    call = _call(form.get("CallSid", ""))
    call.update(ticket=grievance.ticket_id, linked=True)

    if verdict == "yes":
        from app.api.resolution import apply_citizen_feedback

        try:
            apply_citizen_feedback(db, grievance, True, None, None, channel="AI verification call")
        except HTTPException:
            db.rollback()
            return _twiml(_say("आपका जवाब पहले ही दर्ज हो चुका है। " + BYE), "<Hangup/>")
        return _twiml(
            _gather_key(
                f"{P}/rating?{_q(g, c)}",
                "बहुत अच्छा। आपकी पुष्टि के बाद शिकायत बंद कर दी गई है। "
                "काम कैसा लगा? 1 से 5 तक कोई अंक दबाएँ। 5 मतलब बहुत अच्छा, 1 मतलब खराब।",
            ),
            _say(BYE), "<Hangup/>",
        )
    if verdict == "no":
        return _twiml(
            _gather_speech(f"{P}/reason?{_q(g, c)}",
                           "हमें खेद है। थोड़े में बताइए, क्या काम बाकी है? बोलने के बाद रुक जाइए।"),
            _redirect(f"{P}/reason?{_q(g, c)}&none=1"),
        )
    if verdict == "ask":
        action = f"/voice/twilio/gather?t={quote(grievance.ticket_id)}"
        return _twiml(_gather_speech(action, "ज़रूर। अपना सवाल बोलिए।"), _say(BYE))
    # Not understood, or silence. A spoken question gets an answer from Sahayak (with the
    # complaint's facts), then the line keeps listening; silence is asked once more.
    if speech and retry:
        return _answer(db, grievance, call, speech)
    if retry:
        return _twiml(_say("कोई जवाब नहीं मिला। शिकायत अभी खुली रहेगी, हम आपसे फिर पूछेंगे। " + BYE), "<Hangup/>")
    lead = "माफ़ कीजिए, साफ़ समझ नहीं आया। " if speech else "माफ़ कीजिए, कुछ सुनाई नहीं दिया। "
    action = f"{P}/answer?{_q(g, c)}&retry=1"
    return _twiml(
        _gather_key(action, lead + "हल हो गई हो तो हाँ बोलिए या 1 दबाइए। नहीं हुई तो नहीं बोलिए या 2 दबाइए।",
                    speech=True),
        _redirect(f"{action}&silent=1"),
    )


@router.post(f"{P}/reason")
async def reason(request: Request, g: int, c: int, k: str = "", none: int = 0, db: Session = Depends(get_db)) -> Response:
    form = await _form(request)
    checked = _check(db, form, g, c, k)
    if checked is None:
        return _wrong_number()
    grievance, _contact = checked
    speech = (form.get("SpeechResult") or "").strip()
    from app.api.resolution import apply_citizen_feedback

    try:
        apply_citizen_feedback(
            db, grievance, False, resolution_call.reason_from_words(speech), speech[:500] or None,
            channel="AI verification call",
        )
    except HTTPException:
        db.rollback()
        return _twiml(_say("आपका जवाब पहले ही दर्ज हो चुका है। " + BYE), "<Hangup/>")
    db.refresh(grievance)
    from app.services import loop_watchdog

    senior = len(loop_watchdog._audits(db, grievance.id, "reopened")) >= loop_watchdog.REPEAT_REOPEN
    told = ("यह दूसरी बार है, इसलिए शिकायत सीधे वरिष्ठ अधिकारी को भेज दी गई है। " if senior else
            "दोबारा न सुलझने पर यह वरिष्ठ अधिकारी के पास जाएगी। ")
    _call(form.get("CallSid", "")).update(ticket=grievance.ticket_id, linked=True)
    action = f"/voice/twilio/gather?t={quote(grievance.ticket_id)}"
    return _twiml(
        _say("ठीक है। आपकी बात दर्ज हो गई। शिकायत फिर से खोल दी गई है और विभाग को वापस भेजी गई है। " + told),
        _gather_speech(action, "कुछ और पूछना हो तो अभी बोलिए।"),
        _say(BYE), "<Hangup/>",
    )


@router.post(f"{P}/rating")
async def rating(request: Request, g: int, c: int, k: str = "", db: Session = Depends(get_db)) -> Response:
    form = await _form(request)
    checked = _check(db, form, g, c, k)
    if checked is None:
        return _wrong_number()
    grievance, _contact = checked
    digits = (form.get("Digits") or "").strip()
    if digits in {"1", "2", "3", "4", "5"}:
        db.add(AuditLog(grievance_id=grievance.id, action="citizen_rating", actor="citizen",
                        reason=f"Citizen rated the work {digits}/5 on the verification call."))
        db.commit()
    return _twiml(_say(BYE), "<Hangup/>")


_UNREACHED = {"no-answer": "did not answer", "busy": "was busy", "failed": "could not be reached",
              "canceled": "call was cancelled"}


@router.post(f"{P}/status", status_code=204)
async def call_status(request: Request, g: int, c: int, k: str = "", db: Session = Depends(get_db)) -> Response:
    form = await _form(request, require_signature=True)
    state = form.get("CallStatus", "")
    if resolution_call.check_token(g, c, k) and state in _UNREACHED and db.get(Grievance, g) is not None:
        db.add(AuditLog(grievance_id=g, action="verification_call_unanswered", actor="sanket",
                        reason=f"Verification call: the citizen {_UNREACHED[state]}. "
                               "Reminders follow on day 2 and day 4; the complaint stays open for their answer."))
        db.commit()
    return Response(status_code=204)


# ----------------------------------------------------------------------------- demo ringing
def _demo_phone(raw: str) -> str:
    if not get_settings().demo_outbox:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Developer outbox is off (DEMO_OUTBOX=false)")
    try:
        return contact_vault.normalise_indian_mobile(raw)
    except contact_vault.InvalidPhoneError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/dev/verification-call")
def dev_ringing(phone: str) -> dict:
    """Is SANKET ringing this number? The browser phone polls this to show an incoming call."""
    ring = resolution_call.pending_ring(_demo_phone(phone))
    if ring is None:
        return {"ringing": False}
    return {"ringing": True, "ticket_id": ring.ticket_id, "path": ring.path}


class AnswerRequest(BaseModel):
    phone: str = Field(..., min_length=10, max_length=20)
    decline: bool = False


@router.post("/dev/verification-call/answer")
def dev_answer(payload: AnswerRequest, db: Session = Depends(get_db)) -> dict:
    ring = resolution_call.answer_ring(_demo_phone(payload.phone))
    if ring is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No call is ringing for this number.")
    if payload.decline:
        db.add(AuditLog(grievance_id=ring.grievance_id, action="verification_call_unanswered", actor="sanket",
                        reason="Verification call: the citizen declined it. Reminders follow on day 2 and day 4."))
        db.commit()
    return {"ticket_id": ring.ticket_id, "path": ring.path, "declined": payload.decline}
