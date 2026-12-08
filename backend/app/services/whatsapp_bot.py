"""Two-way WhatsApp for a complaint: link, status, confirm or reopen a fix, OTP, and Sahayak.

A message from a WhatsApp number proves the sender holds that number, so linking by
message counts as verified. The first verified number owns a complaint; others are refused.

Commands (Hindi or English, case-insensitive):
- ``START SANKET-2026-XXXXXX`` or ``START <phone code>``  link the complaint, get updates
- ``1`` / ``हाँ`` and ``2`` / ``नहीं``  answer "is it fixed?" after the department resolves it
- ``STATUS``  current stage      ``CODE``  a one-time code for the web page
- ``STOP``    no more updates    anything else  is answered by SANKET Sahayak
"""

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
from app.services import contact_vault, messaging, otp, sahayak
from app.services.phone_code import TICKET_IN_TEXT_RE, find_by_phone_code, find_ticket_in_text, phone_code

logger = logging.getLogger(__name__)

SESSION_TTL_SECONDS = 6 * 3600
_sessions: dict[str, dict] = {}
_seen_ids: deque[str] = deque(maxlen=2000)
_lock = threading.Lock()

STOP_WORDS = {"stop", "unsubscribe", "बंद", "बंद करें", "रोकें"}
YES_WORDS = {"1", "yes", "y", "haan", "han", "ha", "haa", "हाँ", "हां", "हा", "ji haan", "जी हाँ", "ho gaya", "हो गया"}
NO_WORDS = {"2", "no", "n", "nahi", "nahin", "नहीं", "नही", "na", "ना"}
STATUS_WORDS = {"status", "स्थिति", "stithi", "sthiti", "?"}
HELP_WORDS = {"hi", "hello", "help", "menu", "namaste", "नमस्ते", "मदद", "madad", "हेल्प"}
REASONS = ["not_resolved", "partially_resolved", "no_site_visit", "wrong_department", "other"]

HELP_UNLINKED = (
    "नमस्ते! यह SANKET (उत्तर प्रदेश शिकायत हेल्पलाइन) का WhatsApp है।\n"
    "अपनी शिकायत जोड़ने के लिए भेजें: START <टिकट नंबर>\nजैसे: START SANKET-2026-A3F9C1\n\n"
    "Hello! To link your complaint send: START <ticket number>."
)
MENU = (
    "आप कुछ भी पूछ सकते हैं, जैसे \"कब तक ठीक होगा?\"\n"
    "STATUS = स्थिति · CODE = सत्यापन कोड · STOP = अपडेट बंद\n"
    "Ask anything about your complaint, or send STATUS, CODE or STOP."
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
    contact_vault.link_contact(db, grievance, phone, channel="whatsapp", verified=True, opt_in=True)
    sess.update(ticket=grievance.ticket_id, awaiting_reason=False, history=[])
    code = phone_code(grievance.ticket_id)
    code_line = f"\nफ़ोन कोड (IVR): {code}" if code else ""
    return (
        "✅ आपकी शिकायत जुड़ गई। स्थिति बदलने पर हम यहीं सूचना देंगे।\n"
        "Linked. You will get updates here.\n\n" + _status_text(db, grievance) + code_line + "\n\n" + MENU
    )


def _feedback(db: Session, grievance: Grievance, satisfied: bool, reason: Optional[str]) -> str:
    from app.api.resolution import apply_citizen_feedback

    try:
        apply_citizen_feedback(db, grievance, satisfied, reason, None, channel="WhatsApp", notify=False)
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


def handle_message(db: Session, raw_phone: str, text: Optional[str], kind: str = "text") -> Optional[str]:
    """Answer one inbound WhatsApp message and send the reply. Returns the reply text."""
    try:
        phone = contact_vault.normalise_indian_mobile(raw_phone)
    except contact_vault.InvalidPhoneError:
        logger.info("Ignoring WhatsApp message from a non-Indian number")
        return None
    thread = contact_vault.phone_hash(phone)[:16]
    messaging.record("in", thread, contact_vault.mask(phone), text or f"[{kind}]", "whatsapp", "received")
    if kind != "text" or not (text or "").strip():
        reply = ("कृपया अपना सवाल लिखकर भेजें। बोलकर बात करने के लिए SANKET सहायक हेल्पलाइन पर कॉल करें।\n"
                 "Please type your message; to talk, call the SANKET Sahayak line.")
    else:
        try:
            reply = _reply_text(db, phone, text.strip()[:1000])
        except Exception:  # noqa: BLE001 — always answer the citizen
            logger.exception("WhatsApp handler failed")
            db.rollback()
            reply = "क्षमा करें, अभी तकनीकी समस्या है। थोड़ी देर बाद फिर कोशिश करें।\nSorry, please try again shortly."
    messaging.send_text(phone, reply)
    return reply


def reset_sessions() -> None:
    with _lock:
        _sessions.clear()
        _seen_ids.clear()
