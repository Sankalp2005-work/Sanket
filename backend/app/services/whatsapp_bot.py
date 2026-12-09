"""Two-way WhatsApp (and SMS) for a complaint: link, status, confirm or reopen a fix, OTP, Sahayak.

The same conversation runs on SMS to the linked phone (``channel="sms"``, see
``app/services/linked_phone.py``); only the delivery of the reply differs.

A message from a WhatsApp number proves the sender holds that number, so linking by
message counts as verified. The first verified number owns a complaint; others are refused.

Anyone can file a complaint here: an unlinked number that describes a problem is offered
"1 = register" (asked for the place first if none is named); a linked number sends NEW.
The complaint goes through the same pipeline as the web (``registration.register_complaint``).

Commands (Hindi or English, case-insensitive):
- a problem description, or ``NEW`` / ``नई शिकायत``  file a new complaint
- ``START SANKET-2026-XXXXXX`` or ``START <phone code>``  link the complaint, get updates
- ``1`` / ``हाँ`` and ``2`` / ``नहीं``  answer "is it fixed?" after the department resolves it
- ``STATUS``  current stage      ``CODE``  a one-time code for the web page
- ``STOP``    no more updates    ``DELETE``  erase this number (DPDP Act)
- anything else  is answered by SANKET Sahayak
"""

import contextvars
import logging
import re
import threading
import time
from collections import deque
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import CitizenContact, Grievance, GrievanceStatusEnum
from app.services import contact_vault, messaging, otp, registration, sahayak
from app.services.phone_code import TICKET_IN_TEXT_RE, find_by_phone_code, find_ticket_in_text, phone_code
from app.services.urgency_model import SAFETY_ADVICE_EN, SAFETY_ADVICE_HI, safety_signals

logger = logging.getLogger(__name__)

SESSION_TTL_SECONDS = 6 * 3600
_sessions: dict[str, dict] = {}
_seen_ids: deque[str] = deque(maxlen=2000)
_lock = threading.Lock()
# The channel of the message being answered: "whatsapp" or "sms".
_channel: contextvars.ContextVar[str] = contextvars.ContextVar("bot_channel", default="whatsapp")
CHANNEL_NAMES = {"whatsapp": "WhatsApp", "sms": "SMS"}
# Set while handling a transcribed voice note: the ASR confidence (None for typed text).
_voice: contextvars.ContextVar[Optional[float]] = contextvars.ContextVar("bot_voice", default=None)

STOP_WORDS = {"stop", "unsubscribe", "बंद", "बंद करें", "रोकें"}
# DPDP Act: the citizen can have their number deleted, not just muted.
DELETE_WORDS = {"delete", "delete my number", "erase", "मेरा नंबर हटाएँ", "मेरा नंबर हटाओ", "नंबर हटाएँ",
                "mera number hatao", "mera number hataye", "number hatao"}
YES_WORDS = {"1", "yes", "y", "haan", "han", "ha", "haa", "हाँ", "हां", "हा", "ji haan", "जी हाँ", "ho gaya", "हो गया"}
NO_WORDS = {"2", "no", "n", "nahi", "nahin", "नहीं", "नही", "na", "ना"}
STATUS_WORDS = {"status", "स्थिति", "stithi", "sthiti", "?"}
HELP_WORDS = {"hi", "hello", "help", "menu", "namaste", "नमस्ते", "मदद", "madad", "हेल्प"}
REASONS = ["not_resolved", "partially_resolved", "no_site_visit", "wrong_department", "other"]

HELP_UNLINKED = (
    "नमस्ते! यह SANKET (उत्तर प्रदेश शिकायत हेल्पलाइन) है।\n"
    "नई शिकायत: अपनी समस्या लिखकर भेजें: क्या परेशानी है और कहाँ (गाँव/मोहल्ला, ज़िला)।\n"
    "पुरानी शिकायत जोड़ने के लिए भेजें: START <टिकट नंबर>, जैसे START SANKET-2026-A3F9C1\n\n"
    "Hello! Describe your problem and where it is to file a complaint, "
    "or send START <ticket number> to link an existing one."
)
MENU = (
    "आप कुछ भी पूछ सकते हैं, जैसे \"कब तक ठीक होगा?\"\n"
    "STATUS = स्थिति · NEW = नई शिकायत · CODE = सत्यापन कोड · STOP = अपडेट बंद\n"
    "Ask anything about your complaint, or send STATUS, NEW, CODE or STOP."
)
NEW_RE = re.compile(r"^(new|new complaint|नई शिकायत|नयी शिकायत|nayi shikayat|nai shikayat|शिकायत दर्ज करें?)$")
CANCEL_WORDS = {"0", "cancel", "रद्द", "radd"}
ASK_DESCRIBE = (
    "अपनी समस्या लिखिए: क्या परेशानी है और कहाँ है (गाँव/मोहल्ला, ब्लॉक, ज़िला)।\n"
    "Describe the problem and where it is. Send 0 to cancel."
)
ASK_PLACE = (
    "यह समस्या कहाँ है? गाँव या मोहल्ला और ज़िले का नाम लिखिए।\n"
    "Where is this? Send the village or locality and the district."
)
REASON_MENU = (
    "क्षमा करें। कारण चुनें (नंबर भेजें):\n1 = समस्या हल नहीं हुई\n2 = आंशिक समाधान\n"
    "3 = मौके पर कोई नहीं आया\n4 = गलत विभाग\n5 = अन्य\n0 = रद्द करें"
)


def _session(phone: str) -> dict:
    key = contact_vault.phone_hash(phone)
    now = time.time()
    with _lock:
        for k in [k for k, v in _sessions.items() if now - v["at"] > SESSION_TTL_SECONDS]:
            _sessions.pop(k, None)
        sess = _sessions.setdefault(key, {"ticket": None, "awaiting_reason": False, "history": []})
        sess["at"] = now
        return sess


def seen_before(message_id: Optional[str]) -> bool:
    """Meta may deliver a webhook more than once; answer each message only once."""
    if not message_id:
        return False
    with _lock:
        if message_id in _seen_ids:
            return True
        _seen_ids.append(message_id)
        return False


def _status_text(db: Session, grievance: Grievance) -> str:
    facts = sahayak.ticket_facts(db, grievance)
    dept = facts["department_name"] or "संबंधित विभाग"
    lines = [
        f"शिकायत {grievance.ticket_id} ({dept}): {facts['stage_hi'].rstrip('।. ')}।",
        f"Complaint {grievance.ticket_id}: {facts['stage_en']}.",
    ]
    if facts.get("due_on_hi") and grievance.status not in {GrievanceStatusEnum.closed, GrievanceStatusEnum.resolved}:
        lines.append(f"समय-सीमा: {facts['due_on_hi']}" + (" (समय-सीमा निकल चुकी है)" if facts.get("overdue") else ""))
    if grievance.status == GrievanceStatusEnum.resolved:
        lines.append("क्या समस्या सच में हल हो गई? जवाब दें: 1 = हाँ, 2 = नहीं\nIs it really fixed? Reply 1 = Yes, 2 = No.")
    return "\n".join(lines)


def _verified_ticket(db: Session, phone: str, sess: dict) -> Optional[Grievance]:
    phash = contact_vault.phone_hash(phone)
    verified = {
        c.grievance_id: c
        for c in db.execute(
            select(CitizenContact)
            .where(CitizenContact.phone_hash == phash, CitizenContact.verified.is_(True))
            .order_by(CitizenContact.id.desc())
        ).scalars()
    }
    if not verified:
        return None
    if sess.get("ticket"):
        g = db.execute(select(Grievance).where(Grievance.ticket_id == sess["ticket"])).scalar_one_or_none()
        if g is not None and g.id in verified:
            return g
    g = db.get(Grievance, next(iter(verified)))
    sess["ticket"] = g.ticket_id if g else None
    return g


def _link(db: Session, phone: str, grievance: Grievance, sess: dict) -> str:
    owner = contact_vault.owner_contact(db, grievance.id)
    if owner is not None and owner.phone_hash != contact_vault.phone_hash(phone):
        return (
            f"यह शिकायत किसी दूसरे नंबर (…{owner.phone_masked[-4:]}) से जुड़ी है।\n"
            "This complaint is linked to another number."
        )
    contact_vault.link_contact(db, grievance, phone, channel=_channel.get(), verified=True, opt_in=True)
    sess.update(ticket=grievance.ticket_id, awaiting_reason=False, history=[])
    code = phone_code(grievance.ticket_id)
    code_line = f"\nफ़ोन कोड (IVR): {code}" if code else ""
    return (
        "✅ आपकी शिकायत जुड़ गई। स्थिति बदलने पर हम यहीं सूचना देंगे।\n"
        "Linked. You will get updates here.\n\n" + _status_text(db, grievance) + code_line + "\n\n" + MENU
    )


def _confirm_text(text: str) -> str:
    return (
        f"आपकी शिकायत:\n\"{text[:600]}\"\n\n"
        "1 = दर्ज करें · 2 = फिर से लिखें · 0 = रद्द\n"
        "Reply 1 to register it, 2 to rewrite, 0 to cancel."
    )


def _start_draft(db: Session, sess: dict, text: str) -> str:
    """A problem description: confirm before filing, and ask for the place if it is missing."""
    sess["awaiting_new"] = False
    lead = ""
    if safety_signals(text):
        lead = f"⚠️ {SAFETY_ADVICE_HI}\n{SAFETY_ADVICE_EN}\n\n"
    spoken = _voice.get()
    voice = {"spoken": True, "confidence": spoken} if spoken is not None else {}
    if not registration.mentions_place(db, text):
        sess["draft"] = {"text": text[:2000], "stage": "place", **voice}
        return lead + ASK_PLACE
    sess["draft"] = {"text": text[:2000], "stage": "confirm", **voice}
    return lead + _confirm_text(text)


def _draft_reply(db: Session, phone: str, sess: dict, text: str, low: str) -> str:
    draft = sess["draft"]
    if low in CANCEL_WORDS:
        sess.pop("draft", None)
        return "ठीक है, शिकायत दर्ज नहीं की गई।\nCancelled, nothing was filed."
    if draft["stage"] == "place":
        draft["text"] = f"{draft['text']}। स्थान: {text[:300]}"
        draft["stage"] = "confirm"
        return _confirm_text(draft["text"])
    if low in YES_WORDS:
        sess.pop("draft", None)
        reg = registration.register_complaint(
            db, text=draft["text"], channel=_channel.get(), phone=phone, phone_verified=True, opt_in=True,
            spoken=bool(draft.get("spoken")), transcription_confidence=draft.get("confidence"),
        )
        sess.update(ticket=reg.grievance.ticket_id, awaiting_reason=False, history=[])
        return registration.receipt_text(reg.grievance.ticket_id, reg.phone_code, reg.safety, verified=True)
    if low in NO_WORDS:
        sess.pop("draft", None)
        sess["awaiting_new"] = True
        return ASK_DESCRIBE
    return _confirm_text(draft["text"])


def _feedback(db: Session, grievance: Grievance, satisfied: bool, reason: Optional[str]) -> str:
    from app.api.resolution import apply_citizen_feedback

    try:
        apply_citizen_feedback(db, grievance, satisfied, reason, None, channel=CHANNEL_NAMES[_channel.get()],
                               notify=False)
    except HTTPException as exc:
        db.rollback()
        return str(exc.detail)
    if satisfied:
        return (f"धन्यवाद! आपकी पुष्टि के बाद शिकायत {grievance.ticket_id} बंद कर दी गई है।\n"
                f"Thank you. Complaint {grievance.ticket_id} is now closed.")
    return (f"शिकायत {grievance.ticket_id} फिर से खोली गई और विभाग को वापस भेजी गई।\n"
            f"Complaint {grievance.ticket_id} is reopened and sent back to the department.")


def _reply_text(db: Session, phone: str, text: str) -> str:
    sess = _session(phone)
    low = re.sub(r"\s+", " ", text.strip().lower()).strip(" .!।")

    if low in STOP_WORDS:
        contact_vault.opt_out(db, phone)
        return ("अब आपको SANKET से अपडेट नहीं मिलेंगे। फिर शुरू करने के लिए START <टिकट नंबर> भेजें।\n"
                "You will no longer get updates. Send START <ticket> to resume.")

    if low in DELETE_WORDS:
        n = contact_vault.erase_contacts(
            db, contact_vault.contacts_for_phone(db, phone), f"the citizen sent DELETE on {CHANNEL_NAMES[_channel.get()]}"
        )
        with _lock:
            _sessions.pop(contact_vault.phone_hash(phone), None)
        return (f"आपका नंबर {n} शिकायत(ों) से मिटा दिया गया। शिकायतें खुली रहेंगी; स्थिति टिकट नंबर से देख सकते हैं।\n"
                f"Your number was deleted from {n} complaint(s). They stay open; track them by ticket number.")

    if sess.get("draft"):
        return _draft_reply(db, phone, sess, text, low)
    if NEW_RE.match(low):
        sess["awaiting_new"] = True
        return ASK_DESCRIBE
    if sess.get("awaiting_new"):
        if low in CANCEL_WORDS:
            sess["awaiting_new"] = False
            return "ठीक है, रद्द किया।\nCancelled."
        if registration.looks_like_complaint(text):
            return _start_draft(db, sess, text)
        return ASK_DESCRIBE

    start = re.match(r"^(start|join|link|track|शुरू|जोड़ें)\s+(.+)$", low)
    target: Optional[Grievance] = None
    if start:
        target = find_ticket_in_text(db, start.group(2))
        if target is None:
            return "यह टिकट नंबर नहीं मिला। कृपया जाँचें।\nTicket not found. Please check the number."
    elif TICKET_IN_TEXT_RE.search(text):
        target = find_ticket_in_text(db, text)
    elif low.isdigit() and len(low) >= 4 and _verified_ticket(db, phone, sess) is None:
        target = find_by_phone_code(db, low)
    if target is not None:
        return _link(db, phone, target, sess)

    grievance = _verified_ticket(db, phone, sess)
    if grievance is None:
        if registration.looks_like_complaint(text) and low not in HELP_WORDS:
            return _start_draft(db, sess, text)
        return HELP_UNLINKED

    if re.match(r"^(code|otp|कोड)\b", low):
        try:
            code, _ = otp.issue_code(db, grievance, phone)
        except otp.OtpError as exc:
            return exc.message
        return (f"SANKET सत्यापन कोड: {code} (5 मिनट तक मान्य, शिकायत {grievance.ticket_id})। यह किसी को न बताएँ।\n"
                f"Verification code: {code}. Enter it on the tracking page.")

    if sess.get("awaiting_reason"):
        if low == "0":
            sess["awaiting_reason"] = False
            return "ठीक है, रद्द किया।\nCancelled."
        if low.isdigit() and 1 <= int(low) <= len(REASONS):
            sess["awaiting_reason"] = False
            return _feedback(db, grievance, False, REASONS[int(low) - 1])
        return REASON_MENU

    if grievance.status == GrievanceStatusEnum.resolved:
        if low in YES_WORDS:
            return _feedback(db, grievance, True, None)
        if low in NO_WORDS:
            sess["awaiting_reason"] = True
            return REASON_MENU

    if low in STATUS_WORDS:
        return _status_text(db, grievance)
    if low in HELP_WORDS:
        return _status_text(db, grievance) + "\n\n" + MENU

    turn = sahayak.converse(db, grievance, text, history=sess["history"][-8:], allow_notes=True)
    sess["history"] = (sess["history"] + [
        {"role": "user", "content": text[:500]},
        {"role": "assistant", "content": turn.reply[:1000]},
    ])[-12:]
    return turn.reply


VOICE_NOT_HEARD = (
    "🎙️ आपका वॉइस संदेश साफ़ सुनाई नहीं दिया। कृपया शांत जगह से फिर बोलकर भेजें, या लिखकर भेजें।\n"
    "We could not hear your voice note clearly. Please send it again from a quiet place, or type it."
)


def _heard(text: str) -> str:
    return (f"🎙️ आपने कहा: \"{text[:300]}\"\n"
            "(गलत सुना हो तो दोबारा बोलें या लिखें · Wrong? say it again or type it)\n\n")


def _voice_yes_no(db: Session, phone: str, text: str) -> Optional[str]:
    """A short spoken "हाँ जी, हो गया" / "नहीं" counts as 1 / 2 where a yes or no is expected:
    confirming a drafted complaint, or confirming a reported fix."""
    from app.services.resolution_call import understand

    if len(text.split()) > 6:
        return None
    sess = _session(phone)
    draft = sess.get("draft")
    expects = bool(draft and draft.get("stage") == "confirm")
    if not expects and not draft and not sess.get("awaiting_reason"):
        grievance = _verified_ticket(db, phone, sess)
        expects = grievance is not None and grievance.status == GrievanceStatusEnum.resolved
    verdict = understand("", text) if expects else None
    return {"yes": "1", "no": "2"}.get(verdict or "")


def handle_message(
    db: Session, raw_phone: str, text: Optional[str], kind: str = "text", channel: str = "whatsapp",
    voice_confidence: Optional[float] = None,
) -> Optional[str]:
    """Answer one inbound WhatsApp message (or SMS) and send the reply. Returns the reply text.

    ``kind="voice"``: ``text`` is the transcript of a voice note (``voice_confidence`` from ASR);
    ``kind="audio"``: a voice note that could not be transcribed.
    """
    try:
        phone = contact_vault.normalise_indian_mobile(raw_phone)
    except contact_vault.InvalidPhoneError:
        logger.info("Ignoring a %s message from a non-Indian number", channel)
        return None
    marker = _channel.set(channel)
    spoken = kind == "voice" and bool((text or "").strip())
    voice_marker = _voice.set((voice_confidence if voice_confidence is not None else 0.0) if spoken else None)
    try:
        thread = contact_vault.phone_hash(phone)[:16]
        label = "[SMS] " if channel == "sms" else "🎙️ " if spoken else ""
        messaging.record("in", thread, contact_vault.mask(phone), label + (text or f"[{kind}]"), channel, "received")
        if kind == "audio" or (kind == "voice" and not spoken):
            reply = VOICE_NOT_HEARD
        elif spoken and voice_confidence is not None and voice_confidence < voice_min_confidence():
            reply = _heard(text.strip()) + VOICE_NOT_HEARD
        elif kind not in {"text", "voice"} or not (text or "").strip():
            reply = ("कृपया अपना सवाल लिखकर या बोलकर (वॉइस संदेश) भेजें, या SANKET सहायक हेल्पलाइन पर कॉल करें।\n"
                     "Please type your message or send a voice note, or call the SANKET Sahayak line.")
        else:
            try:
                said = text.strip()[:1000]
                if spoken:
                    said = _voice_yes_no(db, phone, said) or said
                reply = _reply_text(db, phone, said)
                if spoken and text.strip()[:200] not in reply:
                    reply = _heard(text.strip()) + reply
            except Exception:  # noqa: BLE001 — always answer the citizen
                logger.exception("%s handler failed", channel)
                db.rollback()
                reply = "क्षमा करें, अभी तकनीकी समस्या है। थोड़ी देर बाद फिर कोशिश करें।\nSorry, please try again shortly."
        if channel == "sms":
            from app.services import sms

            sms.send_plain(phone, reply)
        else:
            messaging.send_text(phone, reply)
        return reply
    finally:
        _voice.reset(voice_marker)
        _channel.reset(marker)


def voice_min_confidence() -> float:
    from app.services.voice_note import MIN_CONFIDENCE

    return MIN_CONFIDENCE


def reset_sessions() -> None:
    with _lock:
        _sessions.clear()
        _seen_ids.clear()
