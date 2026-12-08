"""SANKET Sahayak on a phone line: Twilio voice webhooks (works with a free trial number).

Twilio turns speech into text (``<Gather input="speech">``) and reads replies aloud
(``<Say>``); SANKET answers with the same Sahayak used on the web. Flow:

1. ``/voice/twilio/incoming`` the caller's number is looked up among linked complaints;
   if none, the caller types the complaint's phone code on the keypad.
2. ``/voice/twilio/code``     the typed phone code is checked.
3. ``/voice/twilio/gather``   one spoken question in, one spoken answer out, repeated.

Details given by phone are added to the complaint only when the caller's number is
the one linked to it. Saying "officer" transfers to HANDOFF_NUMBER when one is set.

``POST /voice/twilio/call-me`` (demo mode) makes Twilio call the citizen instead, so a
developer in India can try the line on trial credit without dialling a US number.
"""

import base64
import hashlib
import hmac
import logging
import re
import threading
import time
from typing import Optional
from urllib.parse import quote
from xml.sax.saxutils import escape

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.models import AuditLog, Grievance
from app.services import contact_vault, sahayak
from app.services.phone_code import find_by_phone_code

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/voice/twilio", tags=["voice"])

VOICE = "Polly.Aditi"  # Amazon Polly voice that speaks both hi-IN and en-IN
CALL_TTL_SECONDS = 3600
MAX_TURNS = 12
_calls: dict[str, dict] = {}
_lock = threading.Lock()

_BYE = re.compile(r"(धन्यवाद|शुक्रिया|बस|बाय|bye|thank|dhanyavad|shukriya|that'?s all)", re.IGNORECASE)
_HUMAN = re.compile(r"(अधिकारी से|officer|insaan|इंसान|human|agent|operator)", re.IGNORECASE)


def _twiml(*parts: str) -> Response:
    xml = '<?xml version="1.0" encoding="UTF-8"?><Response>' + "".join(parts) + "</Response>"
    return Response(content=xml, media_type="application/xml")


def _say(text: str, lang: str = "hi") -> str:
    return f'<Say voice="{VOICE}" language="{"hi-IN" if lang == "hi" else "en-IN"}">{escape(text)}</Say>'


def _gather_speech(action: str, prompt: str, lang: str = "hi") -> str:
    return (
        f'<Gather input="speech" language="{"hi-IN" if lang == "hi" else "en-IN"}" speechTimeout="auto" '
        f'timeout="6" action="{escape(action)}" method="POST">{_say(prompt, lang)}</Gather>'
    )


def _gather_digits(action: str, prompt: str) -> str:
    return (
        f'<Gather input="dtmf" finishOnKey="#" timeout="10" numDigits="10" action="{escape(action)}" '
        f'method="POST">{_say(prompt)}</Gather>'
    )


def _call(call_sid: str) -> dict:
    now = time.time()
    with _lock:
        for k in [k for k, v in _calls.items() if now - v["at"] > CALL_TTL_SECONDS]:
            _calls.pop(k, None)
        call = _calls.setdefault(call_sid or "unknown", {"history": [], "turns": 0, "code_tries": 0})
        call["at"] = now
        return call


async def _form(request: Request) -> dict[str, str]:
    form = {k: str(v) for k, v in (await request.form()).items()}
    s = get_settings()
    if s.twilio_validate_signature:
        if not s.twilio_auth_token or not s.public_base_url:
            raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "Set TWILIO_AUTH_TOKEN and PUBLIC_BASE_URL")
        url = s.public_base_url.rstrip("/") + request.url.path + (f"?{request.url.query}" if request.url.query else "")
        data = url + "".join(k + form[k] for k in sorted(form))
        expected = base64.b64encode(hmac.new(s.twilio_auth_token.encode(), data.encode(), hashlib.sha1).digest()).decode()
        if not hmac.compare_digest(request.headers.get("x-twilio-signature", ""), expected):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Bad Twilio signature")
    return form


def _caller_phone(form: dict[str, str]) -> Optional[str]:
    # On a call SANKET placed ("call me") the citizen is the one called, not the caller.
    citizen = form.get("To", "") if form.get("Direction", "").startswith("outbound") else form.get("From", "")
    try:
        return contact_vault.normalise_indian_mobile(citizen)
    except contact_vault.InvalidPhoneError:
        return None


def _ticket_for_caller(db: Session, phone: Optional[str]) -> Optional[Grievance]:
    if not phone:
        return None
    for contact in contact_vault.contacts_for_phone(db, phone):
        if contact.verified:
            return db.get(Grievance, contact.grievance_id)
    return None


def _start_conversation(db: Session, grievance: Grievance, call: dict, caller_linked: bool) -> Response:
    call.update(ticket=grievance.ticket_id, linked=caller_linked)
    facts = sahayak.ticket_facts(db, grievance)
    db.add(
        AuditLog(
            grievance_id=grievance.id,
            action="sahayak_call_started",
            actor="citizen",
            reason="Citizen called the SANKET Sahayak phone line about this complaint.",
        )
    )
    db.commit()
    action = f"/voice/twilio/gather?t={quote(grievance.ticket_id)}"
    return _twiml(
        _gather_speech(action, sahayak.greeting(facts) + " बताइए, मैं आपकी क्या मदद करूँ?"),
        _say("कोई आवाज़ नहीं आई। धन्यवाद, फिर कॉल करें।"),
    )


@router.post("/incoming")
async def incoming(request: Request, db: Session = Depends(get_db)) -> Response:
    form = await _form(request)
    call = _call(form.get("CallSid", ""))
    phone = _caller_phone(form)
    grievance = _ticket_for_caller(db, phone)
    if grievance is not None:
        return _start_conversation(db, grievance, call, caller_linked=True)
    return _twiml(
        _say("नमस्ते, SANKET सहायक में आपका स्वागत है।"),
        _gather_digits(
            "/voice/twilio/code",
            "कृपया अपनी शिकायत का फ़ोन कोड डायल करें और फिर हैश दबाएँ। फ़ोन कोड आपकी रसीद पर लिखा है।",
        ),
        _say("कोई कोड नहीं मिला। धन्यवाद।"),
    )


@router.post("/code")
async def code(request: Request, db: Session = Depends(get_db)) -> Response:
    form = await _form(request)
    call = _call(form.get("CallSid", ""))
    grievance = find_by_phone_code(db, form.get("Digits", ""))
    if grievance is not None:
        phone = _caller_phone(form)
        contact = contact_vault.get_contact(db, grievance.id, phone) if phone else None
        linked = bool(contact and contact.verified)
        return _start_conversation(db, grievance, call, caller_linked=linked)
    call["code_tries"] += 1
    if call["code_tries"] >= 3:
        return _twiml(_say("क्षमा करें, यह कोड नहीं मिला। कृपया अपनी रसीद देखकर फिर कॉल करें। धन्यवाद।"), "<Hangup/>")
    return _twiml(
        _gather_digits("/voice/twilio/code", "यह कोड नहीं मिला। कृपया फ़ोन कोड फिर से डायल करें और हैश दबाएँ।"),
        _say("धन्यवाद।"),
    )


@router.post("/gather")
async def gather(request: Request, t: str = "", db: Session = Depends(get_db)) -> Response:
    form = await _form(request)
    call = _call(form.get("CallSid", ""))
    grievance = db.execute(select(Grievance).where(Grievance.ticket_id == t.strip().upper())).scalar_one_or_none()
    if grievance is None:
        return _twiml(_say("क्षमा करें, शिकायत नहीं मिली। धन्यवाद।"), "<Hangup/>")
    action = f"/voice/twilio/gather?t={quote(grievance.ticket_id)}"
    speech = (form.get("SpeechResult") or "").strip()
    if not speech:
        return _twiml(_gather_speech(action, "माफ़ कीजिए, सुनाई नहीं दिया। कृपया फिर से बोलिए।"), _say("धन्यवाद।"))

    handoff = get_settings().handoff_number.strip()
    if handoff and _HUMAN.search(speech):
        return _twiml(_say("मैं आपको अधिकारी से जोड़ रहा हूँ, कृपया रुकिए।"), f"<Dial>{escape(handoff)}</Dial>")

    turn = sahayak.converse(db, grievance, speech, history=call["history"][-8:], allow_notes=bool(call.get("linked")))
    call["history"] = (call["history"] + [
        {"role": "user", "content": speech[:500]},
        {"role": "assistant", "content": turn.reply[:1000]},
    ])[-12:]
    call["turns"] += 1
    if _BYE.search(speech) or turn.intent == "bye" or call["turns"] >= MAX_TURNS:
        return _twiml(_say(turn.reply, turn.language), "<Hangup/>")
    follow = "और कुछ पूछना है?" if turn.language == "hi" else "Anything else?"
    return _twiml(_gather_speech(action, f"{turn.reply} {follow}", turn.language), _say("धन्यवाद।"))


class CallMeRequest(BaseModel):
    phone: str = Field(..., min_length=10, max_length=20)


@router.post("/call-me")
def call_me(payload: CallMeRequest) -> dict:
    """Have Twilio ring the citizen and run the same conversation (demo mode only).

    A trial account can only call numbers verified in the Twilio console, and plays a
    short trial notice first (press any key to continue).
    """
    s = get_settings()
    if not s.demo_outbox:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Only available in demo mode (DEMO_OUTBOX=true)")
    if not (s.twilio_account_sid.strip() and s.twilio_auth_token.strip() and s.twilio_from_number.strip()
            and s.public_base_url.strip()):
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Set TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_FROM_NUMBER and PUBLIC_BASE_URL first.",
        )
    try:
        phone = contact_vault.normalise_indian_mobile(payload.phone)
    except contact_vault.InvalidPhoneError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    sid = s.twilio_account_sid.strip()
    try:
        resp = httpx.post(
            f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Calls.json",
            data={
                "To": f"+{phone}",
                "From": s.twilio_from_number.strip(),
                "Url": s.public_base_url.rstrip("/") + "/voice/twilio/incoming",
                "Method": "POST",
            },
            auth=(sid, s.twilio_auth_token.strip()),
            timeout=15.0,
        )
    except httpx.HTTPError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"Twilio unreachable: {type(exc).__name__}") from exc
    if resp.status_code >= 400:
        try:
            message = resp.json().get("message") or resp.text[:200]
        except ValueError:
            message = resp.text[:200]
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"Twilio refused the call: {message}")
    return {"calling": contact_vault.mask(phone), "call_sid": resp.json().get("sid")}
