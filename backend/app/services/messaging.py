"""Outgoing WhatsApp messages: Meta's Cloud API when configured, else a developer outbox.

Free for the developer: Meta's WhatsApp test number (developers.facebook.com, no business
verification) can message up to five numbers you add as recipients. Without credentials
every message lands in the in-memory outbox shown at /demo/whatsapp, so the whole flow
(OTP, updates, two-way chat) still works on a laptop with no account at all.
"""

import contextvars
import itertools
import logging
import threading
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

import httpx

from app.core.config import get_settings, is_configured_key

logger = logging.getLogger(__name__)

OUTBOX_SIZE = 300
_outbox: deque[dict] = deque(maxlen=OUTBOX_SIZE)
_outbox_lock = threading.Lock()
_ids = itertools.count(1)
# Set while handling a simulated inbound message: replies must never reach a real phone.
force_demo: contextvars.ContextVar[bool] = contextvars.ContextVar("force_demo", default=False)

# Meta error codes worth explaining to a developer setting up the test number.
_META_ERRORS = {
    131030: "This number is not in the test number's allowed recipients. Add it under "
            "WhatsApp > API Setup > To (up to 5 numbers) in the Meta developer app.",
    131047: "WhatsApp only allows free-form messages within 24 hours of the citizen's last "
            "message. Ask the citizen to send any message to the number first.",
    190: "The WhatsApp access token has expired (temporary tokens last 24 hours). "
         "Generate a new one in the Meta developer app and update WHATSAPP_TOKEN.",
    132001: "The WhatsApp OTP template does not exist or is not approved yet.",
}


@dataclass
class SendResult:
    ok: bool
    transport: str  # whatsapp_cloud | demo
    message_id: Optional[str] = None
    error: Optional[str] = None
    error_code: Optional[int] = None
    extra: dict = field(default_factory=dict)


def whatsapp_configured() -> bool:
    s = get_settings()
    return is_configured_key(s.whatsapp_token) and bool(s.whatsapp_phone_number_id.strip())


def record(direction: str, thread: str, masked: str, text: str, transport: str, status: str,
           message_id: Optional[str] = None, error: Optional[str] = None) -> dict:
    """Keep a copy of a message for the developer outbox (no-op when DEMO_OUTBOX is off)."""
    entry = {
        "id": next(_ids),
        "at": datetime.now(timezone.utc).isoformat(),
        "direction": direction,
        "thread": thread,
        "phone": masked,
        "text": text,
        "transport": transport,
        "status": status,
        "message_id": message_id,
        "error": error,
    }
    if get_settings().demo_outbox:
        with _outbox_lock:
            _outbox.append(entry)
    return entry


def outbox(thread: Optional[str] = None, limit: int = 100) -> list[dict]:
    with _outbox_lock:
        items = [e for e in _outbox if thread is None or e["thread"] == thread]
    return items[-limit:]


def clear_outbox() -> None:
    with _outbox_lock:
        _outbox.clear()


def update_status(message_id: str, status: str, error: Optional[str] = None) -> None:
    """Apply a delivery status from Meta's webhook (sent, delivered, read, failed)."""
    with _outbox_lock:
        for entry in _outbox:
            if entry["message_id"] == message_id:
                entry["status"] = status
                if error:
                    entry["error"] = error


def _thread(phone: str) -> str:
    from app.services.contact_vault import phone_hash

    return phone_hash(phone)[:16]


def _graph_post(payload: dict) -> SendResult:
    s = get_settings()
    url = f"https://graph.facebook.com/{s.whatsapp_api_version}/{s.whatsapp_phone_number_id.strip()}/messages"
    try:
        resp = httpx.post(
            url,
            json=payload,
            headers={"Authorization": f"Bearer {s.whatsapp_token.strip()}"},
            timeout=10.0,
        )
    except httpx.HTTPError as exc:
        return SendResult(False, "whatsapp_cloud", error=f"WhatsApp API unreachable: {type(exc).__name__}")
    if resp.status_code >= 400:
        try:
            err = resp.json().get("error", {})
        except ValueError:
            err = {}
        code = err.get("code")
        detail = _META_ERRORS.get(code) or err.get("message") or f"HTTP {resp.status_code}"
        logger.warning("WhatsApp send failed: code=%s status=%s", code, resp.status_code)
        return SendResult(False, "whatsapp_cloud", error=detail, error_code=code)
    try:
        message_id = resp.json()["messages"][0]["id"]
    except (ValueError, KeyError, IndexError):
        message_id = None
    return SendResult(True, "whatsapp_cloud", message_id=message_id)


def send_text(phone: str, text: str) -> SendResult:
    """Send a WhatsApp text to a normalised number (91XXXXXXXXXX)."""
    from app.services.contact_vault import mask

    text = text.strip()[:4000]
    if whatsapp_configured() and not force_demo.get():
        result = _graph_post(
            {
                "messaging_product": "whatsapp",
                "recipient_type": "individual",
                "to": phone,
                "type": "text",
                "text": {"preview_url": False, "body": text},
            }
        )
    else:
        result = SendResult(True, "demo")
    record("out", _thread(phone), mask(phone), text, result.transport,
           "failed" if not result.ok else ("demo" if result.transport == "demo" else "sent"),
           result.message_id, result.error)
    return result


def send_otp(phone: str, code: str, ticket_id: str) -> SendResult:
    """The one-time code: a plain message, or the approved template outside the 24-hour window."""
    from app.services.contact_vault import mask

    body = (
        f"SANKET: आपका सत्यापन कोड {code} है। यह 5 मिनट तक मान्य है। शिकायत {ticket_id}। "
        f"यह कोड किसी को न बताएँ।\n"
        f"Your SANKET verification code is {code} (valid 5 minutes, complaint {ticket_id}). "
        f"Do not share it."
    )
    result = send_text(phone, body)
    s = get_settings()
    if (not result.ok and result.error_code == 131047 and s.whatsapp_otp_template.strip()
            and not force_demo.get()):
        result = _graph_post(
            {
                "messaging_product": "whatsapp",
                "to": phone,
                "type": "template",
                "template": {
                    "name": s.whatsapp_otp_template.strip(),
                    "language": {"code": s.whatsapp_otp_template_lang},
                    "components": [
                        {"type": "body", "parameters": [{"type": "text", "text": code}]},
                        {"type": "button", "sub_type": "url", "index": "0",
                         "parameters": [{"type": "text", "text": code}]},
                    ],
                },
            }
        )
        record("out", _thread(phone), mask(phone), f"[template {s.whatsapp_otp_template}] code ******",
               "whatsapp_cloud", "sent" if result.ok else "failed", result.message_id, result.error)
    return result


def send_utility(phone: str, text: str, template: str, parameters: list[str]) -> SendResult:
    """Use an approved business-initiated template when configured, including outside chat windows."""
    from app.services.contact_vault import mask

    if not template.strip() or not whatsapp_configured() or force_demo.get():
        return send_text(phone, text)
    result = _graph_post({
        "messaging_product": "whatsapp",
        "to": phone,
        "type": "template",
        "template": {
            "name": template.strip(),
            "language": {"code": get_settings().whatsapp_utility_template_lang.strip() or "hi"},
            "components": [{"type": "body", "parameters": [{"type": "text", "text": value} for value in parameters]}],
        },
    })
    record("out", _thread(phone), mask(phone), f"[template {template.strip()}]", result.transport,
           "sent" if result.ok else "failed", result.message_id, result.error)
    return result


# ----------------------------------------------------------------------------- status updates
_STATUS_TEXT = {
    "overridden": (
        "आपकी शिकायत {ticket} अधिकारी द्वारा {dept} को भेजी गई है।",
        "Your complaint {ticket} has been assigned to {dept} by an officer.",
    ),
    "resolved": (
        "{dept} ने शिकायत {ticket} हल होने की सूचना दी है: \"{reply}\"\nक्या समस्या सच में हल हो गई? "
        "जवाब दें: 1 = हाँ, 2 = नहीं",
        "{dept} reports complaint {ticket} resolved. Is it really fixed? Reply 1 = Yes, 2 = No.",
    ),
    "closed": (
        "धन्यवाद। आपकी पुष्टि के बाद शिकायत {ticket} बंद कर दी गई है।",
        "Thank you. Complaint {ticket} is closed after your confirmation.",
    ),
    "reopened": (
        "शिकायत {ticket} फिर से खोली गई है और वापस {dept} को भेजी गई है।",
        "Complaint {ticket} has been reopened and sent back to {dept}.",
    ),
    "escalated": (
        "शिकायत {ticket} की समय-सीमा निकल गई, इसलिए इसे {level_hi} को भेजा गया है। "
        "शिकायत तब तक खुली रहेगी जब तक आप पुष्टि न करें।",
        "Complaint {ticket} passed its deadline and has been escalated to {level_en}. "
        "It stays open until you confirm it is fixed.",
    ),
    "reminder": (
        "याद दिला रहे हैं: {dept} ने शिकायत {ticket} हल होने की सूचना दी है। क्या समस्या सच में हल हो गई? "
        "जवाब दें: 1 = हाँ, 2 = नहीं। जवाब मिलने तक शिकायत बंद नहीं होगी।",
        "Reminder: {dept} reports complaint {ticket} resolved. Is it really fixed? Reply 1 = Yes, 2 = No. "
        "It will not be closed without your answer.",
    ),
}


def status_message(
    event: str, ticket: str, dept: Optional[str], reply: Optional[str], extra: Optional[dict] = None
) -> Optional[str]:
    texts = _STATUS_TEXT.get(event)
    if texts is None:
        return None
    values = {
        "ticket": ticket, "dept": dept or "विभाग", "reply": (reply or "")[:300],
        "level_hi": "वरिष्ठ अधिकारी", "level_en": "a senior officer", **(extra or {}),
    }
    link = f"{get_settings().public_web_url.rstrip('/')}/track/{ticket}"
    hi = texts[0].format(**values)
    en = texts[1].format(**{**values, "dept": dept or "the department"})
    return f"{hi}\n\n{en}\n{link}\nSTOP भेजें / Send STOP to stop updates."


def _notify(grievance_id: int, event: str, extra: Optional[dict] = None) -> int:
    from sqlalchemy import desc, select

    from app.core.db import get_session_factory
    from app.models import Grievance, GrievanceResolution
    from app.services.contact_vault import decrypt, subscribers

    sent = 0
    with get_session_factory()() as db:
        grievance = db.get(Grievance, grievance_id)
        if grievance is None:
            return 0
        contacts = subscribers(db, grievance_id)
        if not contacts:
            return 0
        latest = db.execute(
            select(GrievanceResolution.note_redacted)
            .where(GrievanceResolution.grievance_id == grievance_id)
            .order_by(desc(GrievanceResolution.id)).limit(1)
        ).scalar_one_or_none()
        text = status_message(
            event, grievance.ticket_id, grievance.department.name if grievance.department else None, latest,
            extra,
        )
        if text is None:
            return 0
        from app.services import sms

        s = get_settings()
        link = f"{s.public_web_url.rstrip('/')}/track/{grievance.ticket_id}"
        for contact in contacts:
            phone = decrypt(contact.phone_encrypted)
            if not phone:
                continue
            phrase = sms.STATUS_PHRASES.get(event, "विभाग ने समाधान बताया, कृपया पुष्टि करें")
            if contact.channel == "sms":
                # Linked by SMS to the linked phone: the citizen may have no WhatsApp at all.
                result = SendResult(False, "skipped")
            else:
                result = send_utility(phone, text, s.whatsapp_status_template, [grievance.ticket_id, phrase, link])
            if result.ok:
                sent += 1
            if sms.wants_sms(contact.channel) or (sms.sms_configured() and (not result.ok or result.transport == "demo")):
                if event == "reminder":
                    sms.send_reminder(phone, grievance.ticket_id)
                else:
                    sms.send_status(phone, grievance.ticket_id, event)
    return sent


def notify_status(grievance_id: int, event: str, extra: Optional[dict] = None) -> None:
    """Tell opted-in citizens about a status change. Never blocks or fails the caller."""

    def run() -> None:
        try:
            _notify(grievance_id, event, extra)
        except Exception:  # noqa: BLE001 — a failed notification must not affect the ticket
            logger.warning("Status notification failed for grievance %s", grievance_id, exc_info=True)

    if get_settings().messaging_sync:
        run()
    else:
        context = contextvars.copy_context()
        threading.Thread(target=context.run, args=(run,), name="notify-status", daemon=True).start()


# ----------------------------------------------------------------------------- voice calls
def twilio_configured() -> bool:
    s = get_settings()
    return bool(
        s.twilio_account_sid.strip() and s.twilio_auth_token.strip() and s.twilio_from_number.strip()
        and s.public_base_url.strip()
    )


def place_call(
    phone: str, purpose: str, path: str = "/voice/twilio/incoming", *, status_path: Optional[str] = None
) -> SendResult:
    """Ring a citizen; Twilio then fetches ``path`` and runs the IVR (feedback keypad etc.).

    Without Twilio credentials (or while simulating) the call is only written to the demo
    outbox, so the whole loop can be shown on a laptop.
    """
    from app.services.contact_vault import mask

    s = get_settings()
    if twilio_configured() and not force_demo.get():
        sid = s.twilio_account_sid.strip()
        base_url = s.public_base_url.rstrip("/")
        form: dict[str, str | list[str]] = {
            "To": f"+{phone}", "From": s.twilio_from_number.strip(), "Url": base_url + path, "Method": "POST",
        }
        if status_path:
            form.update({"StatusCallback": base_url + status_path, "StatusCallbackMethod": "POST",
                         "StatusCallbackEvent": ["initiated", "ringing", "answered", "completed"], "Timeout": "25"})
        try:
            resp = httpx.post(
                f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Calls.json",
                data=form,
                auth=(sid, s.twilio_auth_token.strip()),
                timeout=15.0,
            )
        except httpx.HTTPError as exc:
            result = SendResult(False, "twilio_voice", error=f"Twilio unreachable: {type(exc).__name__}",
                                extra={"outcome_unknown": True})
        else:
            try:
                body = resp.json()
                if not isinstance(body, dict):
                    body = {}
            except ValueError:
                body = {}
            if not resp.is_success:
                result = SendResult(False, "twilio_voice", error=f"Twilio call request returned HTTP {resp.status_code}",
                                    error_code=body.get("code"), extra={"outcome_unknown": resp.status_code >= 500})
            elif not body.get("sid"):
                result = SendResult(False, "twilio_voice", error="Twilio did not return a call SID",
                                    extra={"outcome_unknown": True})
            else:
                result = SendResult(True, "twilio_voice", message_id=body["sid"])
    else:
        result = SendResult(True, "voice_demo")
    record("out", _thread(phone), mask(phone), f"[voice call] {purpose}", result.transport,
           "failed" if not result.ok else ("demo" if result.transport == "voice_demo" else "sent"),
           result.message_id, result.error)
    return result
