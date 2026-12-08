"""SANKET Sahayak on a phone line: Twilio voice webhooks (works with a free trial number).

Twilio turns speech into text (``<Gather input="speech">``) and reads replies aloud
(``<Say>``); SANKET answers with the same Sahayak used on the web. Flow:

1. ``/voice/twilio/incoming`` the caller's number is looked up among linked complaints.
   Unknown caller: press 1 for a new complaint, or type an old complaint's phone code;
   saying nothing at all also starts a new complaint (the easiest path on a basic phone).
   Known caller: ask about the complaint by voice, or press 2 for a new one. If the
   department has reported it fixed, the caller is first asked: 1 = fixed, 2 = not fixed.
2. ``/voice/twilio/code``     the typed phone code (or 1) is checked.
3. ``/voice/twilio/gather``   one spoken question in, one spoken answer out, repeated.
4. ``/voice/twilio/new/*``    register a complaint by voice: describe, place, confirm;
   the caller hears the ticket's phone code twice and gets a WhatsApp receipt if possible.
5. ``/voice/twilio/feedback`` keypad confirmation of a reported fix: the same
   ``apply_citizen_feedback`` as the web page and WhatsApp, so only the citizen closes.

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

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.access import officer_identity
from app.core.config import get_settings
from app.core.db import get_db
from app.models import AuditLog, Grievance, GrievanceResolution, GrievanceStatusEnum
from app.services import contact_vault, intake_callback, messaging, registration, sahayak
from app.services.phone_code import find_by_phone_code, phone_code
from app.services.urgency_model import SAFETY_ADVICE_HI, safety_signals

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


def _action_url(path: str) -> str:
    # Twilio resolves root-relative actions against the origin, dropping the API prefix.
    base = get_settings().public_base_url.strip().rstrip("/")
    return escape(base + path if base and not messaging.force_demo.get() else path)


def _gather_speech(action: str, prompt: str, lang: str = "hi") -> str:
    return (
        f'<Gather input="speech" language="{"hi-IN" if lang == "hi" else "en-IN"}" speechTimeout="auto" '
        f'timeout="6" action="{_action_url(action)}" method="POST">{_say(prompt, lang)}</Gather>'
    )


def _gather_key(action: str, prompt: str, speech: bool = False) -> str:
    """One keypad press (optionally speech too), e.g. 1 = yes, 2 = no."""
    kind = "dtmf speech" if speech else "dtmf"
    return (
        f'<Gather input="{kind}" language="hi-IN" numDigits="1" timeout="8" speechTimeout="auto" '
        f'action="{_action_url(action)}" method="POST">{_say(prompt)}</Gather>'
    )


def _redirect(path: str) -> str:
    return f'<Redirect method="POST">{_action_url(path)}</Redirect>'


def _gather_digits(action: str, prompt: str) -> str:
    return (
        f'<Gather input="dtmf" finishOnKey="#" timeout="10" numDigits="10" action="{_action_url(action)}" '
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


SIMULATOR_HEADER = "x-sanket-simulator"


async def _form(request: Request, *, require_signature: bool = False) -> dict[str, str]:
    form = {k: str(v) for k, v in (await request.form()).items()}
    s = get_settings()
    if not require_signature and s.demo_outbox and request.headers.get(SIMULATOR_HEADER) == "1":
        # The browser phone simulator at /demo/phone (demo mode only): replies and receipts
        # go to the developer outbox, never to a real phone.
        messaging.force_demo.set(True)
        return form
    if require_signature or s.twilio_validate_signature:
        if not s.twilio_auth_token or not s.public_base_url:
            raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "Set TWILIO_AUTH_TOKEN and PUBLIC_BASE_URL")
        url = s.public_base_url.strip().rstrip("/") + request.url.path + (f"?{request.url.query}" if request.url.query else "")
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
    """The caller's latest complaint. A call from a number typed in at filing (web or CSC)
    proves the citizen holds it, so that number becomes verified here."""
    if not phone:
        return None
    for contact in contact_vault.contacts_for_phone(db, phone):
        grievance = db.get(Grievance, contact.grievance_id)
        if grievance is None:
            continue
        if contact.verified:
            return grievance
        if contact.channel in contact_vault.FILING_CHANNELS:
            owner = contact_vault.owner_contact(db, grievance.id)
            if owner is None or owner.phone_hash == contact.phone_hash:
                contact_vault.link_contact(db, grievance, phone, channel="phone", verified=True, opt_in=True)
                return grievance
    return None


def _awaiting_confirmation(db: Session, grievance: Grievance) -> bool:
    if grievance.status != GrievanceStatusEnum.resolved:
        return False
    latest = db.execute(
        select(GrievanceResolution).where(GrievanceResolution.grievance_id == grievance.id)
        .order_by(GrievanceResolution.id.desc()).limit(1)
    ).scalar_one_or_none()
    return latest is not None and latest.citizen_satisfied is None


def _ask_if_fixed(db: Session, grievance: Grievance, call: dict) -> Response:
    call.update(ticket=grievance.ticket_id, linked=True)
    facts = sahayak.ticket_facts(db, grievance)
    dept = facts["department_name"] or "विभाग"
    last = registration.spoken_code(grievance.ticket_id[-6:])
    action = f"/voice/twilio/feedback?t={quote(grievance.ticket_id)}"
    return _twiml(
        _gather_key(
            action,
            f"नमस्ते। आपकी शिकायत, जिसके आख़िरी अंक {last} हैं, के बारे में {dept} ने बताया है कि समस्या हल "
            "हो गई है। अगर समस्या सच में हल हो गई है तो 1 दबाएँ। अगर नहीं हुई तो 2 दबाएँ। "
            "कुछ और पूछना हो तो 3 दबाएँ।",
        ),
        _say("कोई जवाब नहीं मिला। शिकायत खुली रहेगी, हम आपसे फिर पूछेंगे। धन्यवाद।"),
        "<Hangup/>",
    )


def _known_caller(db: Session, grievance: Grievance, call: dict) -> Response:
    if _awaiting_confirmation(db, grievance):
        return _ask_if_fixed(db, grievance, call)
    call.update(ticket=grievance.ticket_id, linked=True)
    facts = sahayak.ticket_facts(db, grievance)
    _audit_call(db, grievance)
    action = f"/voice/twilio/menu?t={quote(grievance.ticket_id)}"
    return _twiml(
        _gather_key(
            action,
            sahayak.greeting(facts) + " अपना सवाल बोलिए। नई शिकायत दर्ज करनी हो तो 2 दबाएँ।",
            speech=True,
        ),
        _say("कोई आवाज़ नहीं आई। धन्यवाद, फिर कॉल करें।"),
    )


def _audit_call(db: Session, grievance: Grievance) -> None:
    db.add(
        AuditLog(
            grievance_id=grievance.id,
            action="sahayak_call_started",
            actor="citizen",
            reason="Citizen called the SANKET Sahayak phone line about this complaint.",
        )
    )
    db.commit()


def _start_conversation(db: Session, grievance: Grievance, call: dict, caller_linked: bool) -> Response:
    call.update(ticket=grievance.ticket_id, linked=caller_linked)
    facts = sahayak.ticket_facts(db, grievance)
    _audit_call(db, grievance)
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
        return _known_caller(db, grievance, call)
    return _twiml(
        _say("नमस्ते, उत्तर प्रदेश शिकायत सहायता, SANKET में आपका स्वागत है।"),
        _gather_digits(
            "/voice/twilio/code",
            "नई शिकायत दर्ज करने के लिए 1 दबाएँ, फिर हैश। अगर पहले से शिकायत है, तो उसका फ़ोन कोड "
            "डायल करें और हैश दबाएँ। फ़ोन कोड आपकी रसीद पर लिखा है। या बस रुकिए, और अपनी समस्या बोलिए।",
        ),
        _redirect("/voice/twilio/new"),
    )


@router.post("/menu")
async def menu(request: Request, t: str = "", db: Session = Depends(get_db)) -> Response:
    """Known caller: 2 = new complaint, 1 = talk, or a spoken question about the complaint."""
    form = await _form(request)
    call = _call(form.get("CallSid", ""))
    digits = (form.get("Digits") or "").strip()
    if digits == "2":
        return _new_prompt()
    grievance = _by_ticket(db, t)
    if grievance is None:
        return _twiml(_say("क्षमा करें, शिकायत नहीं मिली। धन्यवाद।"), "<Hangup/>")
    speech = (form.get("SpeechResult") or "").strip()
    if speech:
        return _answer(db, grievance, call, speech)
    action = f"/voice/twilio/gather?t={quote(grievance.ticket_id)}"
    return _twiml(_gather_speech(action, "बताइए, मैं आपकी क्या मदद करूँ?"), _say("धन्यवाद।"))


@router.post("/code")
async def code(request: Request, db: Session = Depends(get_db)) -> Response:
    form = await _form(request)
    call = _call(form.get("CallSid", ""))
    digits = (form.get("Digits") or "").strip()
    if digits in {"1", "0"}:
        return _new_prompt()
    grievance = find_by_phone_code(db, digits)
    if grievance is not None:
        phone = _caller_phone(form)
        contact = contact_vault.get_contact(db, grievance.id, phone) if phone else None
        linked = bool(contact and contact.verified)
        if linked and _awaiting_confirmation(db, grievance):
            return _ask_if_fixed(db, grievance, call)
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
    grievance = _by_ticket(db, t)
    if grievance is None:
        return _twiml(_say("क्षमा करें, शिकायत नहीं मिली। धन्यवाद।"), "<Hangup/>")
    action = f"/voice/twilio/gather?t={quote(grievance.ticket_id)}"
    speech = (form.get("SpeechResult") or "").strip()
    if not speech:
        return _twiml(_gather_speech(action, "माफ़ कीजिए, सुनाई नहीं दिया। कृपया फिर से बोलिए।"), _say("धन्यवाद।"))
    return _answer(db, grievance, call, speech)


def _by_ticket(db: Session, ticket: str) -> Optional[Grievance]:
    if not ticket.strip():
        return None
    return db.execute(select(Grievance).where(Grievance.ticket_id == ticket.strip().upper())).scalar_one_or_none()


def _answer(db: Session, grievance: Grievance, call: dict, speech: str) -> Response:
    action = f"/voice/twilio/gather?t={quote(grievance.ticket_id)}"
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


# ----------------------------------------------------------------------------- new complaint by voice
MAX_SPEECH_RETRIES = 2


def _new_prompt(retry: bool = False) -> Response:
    lead = "माफ़ कीजिए, सुनाई नहीं दिया। " if retry else ""
    return _twiml(
        _gather_speech(
            "/voice/twilio/new/describe",
            lead + "अपनी समस्या बताइए: क्या परेशानी है, और कहाँ है: गाँव या मोहल्ला, ब्लॉक और ज़िला। "
            "बोलने के बाद रुक जाइए।",
        ),
        _redirect("/voice/twilio/new/describe"),
    )


def _confirm_prompt(call: dict) -> Response:
    text = call["draft"]["text"]
    return _twiml(
        _gather_key(
            "/voice/twilio/new/confirm",
            f"आपने बताया: {text[:400]}। यह सही है तो 1 दबाएँ। फिर से बोलने के लिए 2 दबाएँ।",
        ),
        # No key pressed: register anyway rather than lose the complaint.
        _redirect("/voice/twilio/new/confirm?auto=1"),
    )


@router.post("/new")
async def new_complaint(request: Request) -> Response:
    form = await _form(request)
    call = _call(form.get("CallSid", ""))
    call.pop("draft", None)
    call["speech_tries"] = 0
    return _new_prompt()


@router.post("/new/describe")
async def new_describe(request: Request, db: Session = Depends(get_db)) -> Response:
    form = await _form(request)
    call = _call(form.get("CallSid", ""))
    speech = (form.get("SpeechResult") or "").strip()
    if not registration.looks_like_complaint(speech):
        call["speech_tries"] = call.get("speech_tries", 0) + 1
        if call["speech_tries"] > MAX_SPEECH_RETRIES:
            return _twiml(
                _say("क्षमा करें, आपकी बात समझ नहीं आई। कृपया 1076 पर कॉल करके अधिकारी से बात करें। धन्यवाद।"),
                "<Hangup/>",
            )
        return _new_prompt(retry=True)
    try:
        confidence = float(form.get("Confidence") or 0) or None
    except ValueError:
        confidence = None
    call["draft"] = {"text": speech[:2000], "confidence": confidence, "place_asked": False}
    parts = []
    if safety_signals(speech):
        parts.append(_say(SAFETY_ADVICE_HI))
    if not registration.mentions_place(db, speech):
        call["draft"]["place_asked"] = True
        parts.append(_gather_speech(
            "/voice/twilio/new/place",
            "कृपया जगह भी बताइए: गाँव या मोहल्ला, और ज़िले का नाम।",
        ))
        parts.append(_redirect("/voice/twilio/new/place"))
        return _twiml(*parts)
    return _twiml(*parts, *_strip(_confirm_prompt(call)))


def _strip(resp: Response) -> list[str]:
    """Inner verbs of a TwiML response, to prepend another <Say>."""
    body = resp.body.decode()
    inner = body.split("<Response>", 1)[1].rsplit("</Response>", 1)[0]
    return [inner]


@router.post("/new/place")
async def new_place(request: Request) -> Response:
    form = await _form(request)
    call = _call(form.get("CallSid", ""))
    if "draft" not in call:
        return _new_prompt()
    place = (form.get("SpeechResult") or "").strip()
    if place:
        call["draft"]["text"] = f"{call['draft']['text']}। स्थान: {place[:300]}"
    return _confirm_prompt(call)


@router.post("/new/confirm")
async def new_confirm(request: Request, auto: int = 0, db: Session = Depends(get_db)) -> Response:
    form = await _form(request)
    call = _call(form.get("CallSid", ""))
    digits = (form.get("Digits") or "").strip()
    if call.get("registered"):
        return _receipt(call["registered"], call.get("registered_code"), bool(call.get("registered_phone")))
    if "draft" not in call:
        return _new_prompt()
    if digits == "2":
        call.pop("draft", None)
        return _new_prompt()
    if digits not in {"1", ""} and not auto:
        return _confirm_prompt(call)
    phone = _caller_phone(form)
    draft = call["draft"]
    reg = registration.register_complaint(
        db,
        text=draft["text"],
        channel="phone",
        phone=phone,
        phone_verified=bool(phone),
        opt_in=bool(phone),
        spoken=True,
        transcription_confidence=draft.get("confidence"),
    )
    if auto and digits == "":
        db.add(AuditLog(
            grievance_id=reg.grievance.id, action="phone_registration_unconfirmed", actor="citizen",
            reason="Caller did not press 1 to confirm the read-back; registered anyway so the "
                   "complaint is not lost. The officer should check the transcript.",
        ))
        db.commit()
    call.pop("draft", None)
    call.update(registered=reg.grievance.ticket_id, registered_code=reg.phone_code,
                registered_phone=phone, ticket=reg.grievance.ticket_id, linked=bool(phone))
    if phone:
        registration.send_receipt(phone, reg, verified=True, channel="phone")
    return _receipt(reg.grievance.ticket_id, reg.phone_code, bool(phone))


def _receipt(ticket: str, code: Optional[str], has_phone: bool) -> Response:
    spoken = registration.spoken_code(code)
    lines = ["आपकी शिकायत दर्ज हो गई है।"]
    if spoken:
        lines += [f"आपका फ़ोन कोड है: {spoken}।", f"फिर से सुनिए: {spoken}।", "इसे लिख लीजिए।"]
    if has_phone:
        lines.append(
            "विभाग का काम पूरा होने पर हम इसी नंबर पर पूछेंगे कि समस्या हल हुई या नहीं। "
            "जब तक आप हाँ नहीं कहेंगे, शिकायत बंद नहीं होगी। स्थिति जानने के लिए इसी नंबर से कॉल करें।"
        )
    else:
        lines.append("स्थिति जानने के लिए कॉल करके यही फ़ोन कोड डायल करें।")
    lines.append("धन्यवाद।")
    return _twiml(_say(" ".join(lines)), "<Hangup/>")


# ----------------------------------------------------------------------------- keypad confirmation
FEEDBACK_REASONS_SPOKEN = (
    "कारण चुनें। समस्या हल नहीं हुई तो 1। आंशिक समाधान हुआ तो 2। मौके पर कोई नहीं आया तो 3। "
    "गलत विभाग को भेजी गई तो 4। कोई और कारण हो तो 5 दबाएँ।"
)
_REASONS = ["not_resolved", "partially_resolved", "no_site_visit", "wrong_department", "other"]


def _caller_owns(db: Session, grievance: Grievance, form: dict[str, str]) -> bool:
    phone = _caller_phone(form)
    owner = contact_vault.owner_contact(db, grievance.id)
    return bool(phone and owner and owner.verified and owner.phone_hash == contact_vault.phone_hash(phone))


def _record_feedback(db: Session, grievance: Grievance, satisfied: bool, reason: Optional[str]) -> Response:
    from app.api.resolution import apply_citizen_feedback

    try:
        apply_citizen_feedback(db, grievance, satisfied, reason, None, channel="phone keypad")
    except HTTPException:
        db.rollback()
        return _twiml(_say("यह शिकायत अभी पुष्टि के लिए खुली नहीं है। धन्यवाद।"), "<Hangup/>")
    if satisfied:
        return _twiml(_say("धन्यवाद। आपकी पुष्टि के बाद शिकायत बंद कर दी गई है।"), "<Hangup/>")
    return _twiml(
        _say("शिकायत फिर से खोल दी गई है और विभाग को वापस भेजी गई है। दोबारा न सुलझने पर यह वरिष्ठ "
             "अधिकारी के पास जाएगी। धन्यवाद।"),
        "<Hangup/>",
    )


@router.post("/feedback")
async def feedback(request: Request, t: str = "", db: Session = Depends(get_db)) -> Response:
    form = await _form(request)
    call = _call(form.get("CallSid", ""))
    grievance = _by_ticket(db, t)
    if grievance is None:
        return _twiml(_say("क्षमा करें, शिकायत नहीं मिली। धन्यवाद।"), "<Hangup/>")
    digits = (form.get("Digits") or "").strip()
    if digits == "3":
        return _start_conversation(db, grievance, call, caller_linked=_caller_owns(db, grievance, form))
    if digits not in {"1", "2"}:
        return _ask_if_fixed(db, grievance, call)
    if not _caller_owns(db, grievance, form):
        return _twiml(
            _say("यह पुष्टि केवल शिकायत से जुड़े मोबाइल नंबर से की जा सकती है। धन्यवाद।"), "<Hangup/>"
        )
    if digits == "1":
        return _record_feedback(db, grievance, True, None)
    return _twiml(
        _gather_key(f"/voice/twilio/feedback/reason?t={quote(grievance.ticket_id)}", FEEDBACK_REASONS_SPOKEN),
        _redirect(f"/voice/twilio/feedback/reason?t={quote(grievance.ticket_id)}&none=1"),
    )


@router.post("/feedback/reason")
async def feedback_reason(request: Request, t: str = "", none: int = 0, db: Session = Depends(get_db)) -> Response:
    form = await _form(request)
    grievance = _by_ticket(db, t)
    if grievance is None:
        return _twiml(_say("क्षमा करें, शिकायत नहीं मिली। धन्यवाद।"), "<Hangup/>")
    if not _caller_owns(db, grievance, form):
        return _twiml(_say("यह पुष्टि केवल शिकायत से जुड़े मोबाइल नंबर से की जा सकती है। धन्यवाद।"), "<Hangup/>")
    digits = (form.get("Digits") or "").strip()
    if digits.isdigit() and 1 <= int(digits) <= len(_REASONS):
        reason = _REASONS[int(digits) - 1]
    else:
        reason = "not_resolved" if none else None
    if reason is None:
        return _twiml(
            _gather_key(f"/voice/twilio/feedback/reason?t={quote(grievance.ticket_id)}", FEEDBACK_REASONS_SPOKEN),
            _redirect(f"/voice/twilio/feedback/reason?t={quote(grievance.ticket_id)}&none=1"),
        )
    return _record_feedback(db, grievance, False, reason)


class CallMeRequest(BaseModel):
    phone: str = Field(..., min_length=10, max_length=20)


@router.post("/intake-callback")
async def intake_call(request: Request, id: int, db: Session = Depends(get_db)) -> Response:
    form = await _form(request, require_signature=True)
    job = intake_callback.match_call(db, id, form)
    if job is None or job.state in intake_callback.FINAL_STATES:
        return _twiml("<Hangup/>")
    intake_callback.update_status(job, "in-progress")
    db.commit()
    return _twiml(
        _gather_key(f"{intake_callback.PATH}/verify?id={id}",
                    "नमस्ते। यह संकेत से आपकी शिकायत दर्ज होने की पुष्टि के लिए कॉल है। "
                    "अगर आपने यह कॉल माँगी थी, तो अपना नंबर सत्यापित करने के लिए 1 दबाएँ।"),
        _say("धन्यवाद। आप अपनी रसीद से शिकायत की स्थिति देख सकते हैं।"),
        "<Hangup/>",
    )


@router.post("/intake-callback/verify")
async def verify_intake_call(request: Request, id: int, db: Session = Depends(get_db)) -> Response:
    form = await _form(request, require_signature=True)
    job = intake_callback.match_call(db, id, form)
    if job is None or form.get("Digits") != "1" or not intake_callback.verify_keypress(db, job):
        return _twiml(_say("नंबर का सत्यापन नहीं हुआ। धन्यवाद।"), "<Hangup/>")
    grievance = db.get(Grievance, id)
    if grievance is None:
        return _twiml("<Hangup/>")
    code = registration.spoken_code(phone_code(grievance.ticket_id))
    call = _call(form["CallSid"])
    call.update(ticket=grievance.ticket_id, linked=True)
    return _twiml(
        _say(f"आपका नंबर सत्यापित हो गया है। शिकायत दर्ज है। उसका फ़ोन कोड है, {code}। फिर से, {code}।"),
        _gather_speech(f"/voice/twilio/gather?t={quote(grievance.ticket_id)}",
                       "अपनी शिकायत की स्थिति पूछनी है तो अभी बोलें।"),
        _say("धन्यवाद।"), "<Hangup/>",
    )


@router.post("/intake-callback/status", status_code=204)
async def intake_call_status(request: Request, id: int, db: Session = Depends(get_db)) -> Response:
    form = await _form(request, require_signature=True)
    job = intake_callback.match_call(db, id, form)
    if job is not None:
        intake_callback.update_status(job, form.get("CallStatus", ""))
        db.commit()
    return Response(status_code=204)


@router.post("/call-me")
def call_me(payload: CallMeRequest, request: Request) -> dict:
    """Have Twilio ring the citizen and run the same conversation (demo mode only).

    A trial account can only call numbers verified in the Twilio console, and plays a
    short trial notice first (press any key to continue).
    """
    s = get_settings()
    if not s.demo_outbox:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Only available in demo mode (DEMO_OUTBOX=true)")
    if officer_identity(request) is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Officer access key required.")
    if not intake_callback.ready():
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Set up signed Twilio calling and the test recipient list first.",
        )
    try:
        phone = contact_vault.normalise_indian_mobile(payload.phone)
    except contact_vault.InvalidPhoneError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    if not intake_callback.can_call(phone):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This number is outside the test recipient list.")
    result = messaging.place_call(phone, "Officer-requested phone demo")
    if not result.ok or result.transport != "twilio_voice":
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, result.error or "Twilio did not accept the call.")
    return {"calling": contact_vault.mask(phone), "call_sid": result.message_id}
