"""Filing a complaint from any channel: web, a CSC helper, WhatsApp chat, or a phone call.

Every channel goes through ``register_complaint`` so a complaint filed by voice on a basic
phone gets exactly what one filed on the web gets: PII redaction before storage, the same
audit trail, the same AI triage with the dual-key gate, and the same "open until the
citizen confirms" rule. The citizen's number (when known) is linked encrypted, and a
receipt with the ticket number and the keypad phone code goes back on the channel used.
"""

import logging
import threading
from dataclasses import dataclass
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Block, District, Grievance, GrievanceStatusEnum, InputModeEnum
from app.services import contact_vault, messaging
from app.services.dialect_normaliser import normalise_dialect
from app.services.geo_gazetteer import detect_district
from app.services.phone_code import phone_code
from app.services.pii_redactor import redact
from app.services.ticket_id import detect_script_language
from app.services.urgency_model import SAFETY_ADVICE_EN, SAFETY_ADVICE_HI, safety_signals

logger = logging.getLogger(__name__)

MIN_COMPLAINT_CHARS = 12

CHANNEL_LABELS = {
    "web": "web portal",
    "intake": "web portal (with mobile number)",
    "csc": "CSC / helper-assisted filing",
    "whatsapp": "WhatsApp chat",
    "sms": "SMS to the SANKET number (linked phone)",
    "phone": "phone call (IVR)",
}


@dataclass
class Registered:
    grievance: Grievance
    phone_code: Optional[str]
    safety: bool
    linked_masked: Optional[str]


def mentions_place(db: Session, text: str) -> bool:
    """True when the text names a UP district or block, so triage can route it to an office."""
    districts = db.execute(select(District.id, District.name)).all()
    names = {i: n for i, n in districts}
    blocks = {b.name: names[b.district_id] for b in db.execute(select(Block)).scalars() if b.district_id in names}
    return detect_district(text, names.values(), blocks).district is not None


def looks_like_complaint(text: str) -> bool:
    """A free-text message long enough to be a complaint rather than "hi" or "ok"."""
    stripped = " ".join(text.split())
    return len(stripped) >= MIN_COMPLAINT_CHARS and len(stripped.split()) >= 3


def _start_triage(grievance_id: int) -> None:
    from app.services.canonicaliser import run_canonicalisation_background

    def run() -> None:
        try:
            run_canonicalisation_background(grievance_id)
        except Exception:  # noqa: BLE001 — triage failure leaves the ticket pending for an officer
            logger.exception("Triage failed for grievance %s", grievance_id)

    if get_settings().messaging_sync:
        run()
    else:
        threading.Thread(target=run, name="triage", daemon=True).start()


def register_complaint(
    db: Session,
    *,
    text: str,
    channel: str,
    phone: Optional[str] = None,
    phone_verified: bool = False,
    opt_in: bool = False,
    spoken: bool = False,
    transcription_confidence: Optional[float] = None,
    start_triage: bool = True,
) -> Registered:
    """Store a complaint (redacted), link the citizen's number, start triage. Commits.

    ``phone`` must already be normalised (91XXXXXXXXXX). ``phone_verified`` is true only
    when the channel itself proves the citizen holds the number: a WhatsApp message or a
    phone call from it. A number typed into a form is linked unverified until an OTP or a
    call or message from it proves it.
    """
    from app.api.intake import _persist_grievance_with_audit

    source = normalise_dialect(text) if spoken else None
    body = source.normalized_text if source is not None else text
    redaction = redact(body.strip()[:5000])
    language = detect_script_language(redaction.redacted_text)
    how = CHANNEL_LABELS.get(channel, channel)
    grievance = _persist_grievance_with_audit(
        db,
        raw_text_redacted=redaction.redacted_text,
        input_mode=InputModeEnum.voice if spoken else InputModeEnum.text,
        language=language,
        initial_status=GrievanceStatusEnum.pending,
        created_reason=f"Grievance filed via {how}" + (
            f" (speech recognised by the phone line, confidence {transcription_confidence:.2f})"
            if spoken and transcription_confidence else ""
        ),
        redaction=redaction,
        transcription_confidence=transcription_confidence if spoken else None,
    )
    masked = None
    if phone:
        contact = contact_vault.link_contact(
            db, grievance, phone, channel=channel, verified=phone_verified, opt_in=opt_in
        )
        masked = contact.phone_masked
    if start_triage:
        _start_triage(grievance.id)
    return Registered(
        grievance=grievance,
        phone_code=phone_code(grievance.ticket_id),
        safety=bool(safety_signals(redaction.redacted_text)),
        linked_masked=masked,
    )


def receipt_text(ticket_id: str, code: Optional[str], safety: bool, verified: bool) -> str:
    """The WhatsApp receipt: ticket, keypad code, tracking link, and what happens next."""
    link = f"{get_settings().public_web_url.rstrip('/')}/track/{ticket_id}"
    lines = []
    if safety:
        lines += [f"⚠️ {SAFETY_ADVICE_HI}", SAFETY_ADVICE_EN, ""]
    lines += [
        f"✅ आपकी शिकायत दर्ज हो गई। टिकट नंबर: {ticket_id}",
        f"फ़ोन कोड (बिना इंटरनेट, कॉल पर): {code}" if code else "",
        "शिकायत तभी बंद होगी जब आप खुद कहेंगे कि समस्या हल हो गई।",
        "",
        f"Complaint registered: {ticket_id}." + (f" Phone code: {code}." if code else ""),
        "It stays open until you confirm the problem is fixed.",
        link,
    ]
    if not verified:
        lines += [
            "",
            f"इस नंबर पर अपडेट पाने के लिए जवाब में भेजें: START {ticket_id}",
            f"To get updates on this number, reply: START {ticket_id}",
        ]
    else:
        lines += ["", "STATUS = स्थिति · STOP = अपडेट बंद"]
    return "\n".join(line for line in lines if line is not None).replace("\n\n\n", "\n\n")


def send_receipt(phone: str, reg: Registered, verified: bool, channel: str = "whatsapp") -> None:
    """Send the receipt on WhatsApp, and by DLT SMS to phone/CSC filers. Never fails the filing."""
    from app.services import sms

    try:
        s = get_settings()
        ticket = reg.grievance.ticket_id
        result = messaging.send_utility(
            phone, receipt_text(ticket, reg.phone_code, reg.safety, verified), s.whatsapp_receipt_template,
            [ticket, reg.phone_code or "–", f"{s.public_web_url.rstrip('/')}/track/{ticket}"],
        )
        if sms.wants_sms(channel) or (sms.sms_configured() and (not result.ok or result.transport == "demo")):
            sms.send_receipt(phone, ticket, reg.phone_code)
    except Exception:  # noqa: BLE001
        logger.warning("Receipt could not be sent for %s", reg.grievance.ticket_id, exc_info=True)


def spoken_code(code: Optional[str]) -> str:
    """"482915" -> "4 8 2 9 1 5", so a text-to-speech voice reads digit by digit."""
    return " ".join(code or "")
