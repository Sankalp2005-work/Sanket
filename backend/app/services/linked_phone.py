"""The linked phone: an ordinary Indian SIM in an Android phone as SANKET's local number.

The phone runs the open-source httpSMS app (https://httpsms.com). It forwards two kinds of
events to ``POST /sms/httpsms/webhook``:

- ``message.phone.received``: a citizen sent an SMS. It goes through the same conversation as
  WhatsApp (``whatsapp_bot.handle_message(channel="sms")``): describe a problem to file a
  complaint, ``STATUS``, ``1``/``2`` after a fix, ``CODE``, ``STOP``, ``DELETE``, or a question
  for Sahayak. Works on any basic phone, no internet needed.
- ``message.call.missed``: a citizen gave the number a missed call (a habit most Indian
  callers know, free for them). SANKET calls back with the keypad menu (press 1 / press 2)
  when Twilio can reach the number, otherwise it answers by SMS: the complaint's status and
  "is it fixed? reply 1 or 2", or how to file by SMS.

Webhooks carry an HS256 JWT signed with the key chosen in httpSMS; unsigned or forged
calls are refused. Each number gets at most one missed-call answer per cooldown, and the
linked SIM's SMS allowance is protected by a daily cap per number (``sms.py``).

Why no IVR on the phone itself: Android does not let apps hear or play audio inside a
mobile call, so the keypad menu runs on a voice provider (Twilio), which rings the citizen.
"""

import base64
import hashlib
import hmac
import json
import logging
import threading
import time
from collections import deque
from typing import Optional

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.services import contact_vault, intake_callback, messaging, sms, whatsapp_bot

logger = logging.getLogger(__name__)

_seen: deque[str] = deque(maxlen=2000)
_last_answer: dict[str, float] = {}
_lock = threading.Lock()
JWT_LEEWAY_SECONDS = 300

SMS_HOW_TO_FILE = (
    "नमस्ते! यह SANKET शिकायत नंबर है। शिकायत दर्ज करने के लिए इसी नंबर पर SMS में लिखें: "
    "क्या समस्या है और कहाँ (गाँव/मोहल्ला, ज़िला)। पुरानी शिकायत: START <फ़ोन कोड>।\n"
    "SANKET: SMS your problem and where it is to file a complaint."
)


class WebhookAuthError(Exception):
    pass


def _b64url_decode(part: str) -> bytes:
    return base64.urlsafe_b64decode(part + "=" * (-len(part) % 4))


def verify_jwt(authorization: str, key: str, now: Optional[float] = None) -> dict:
    """Check httpSMS's ``Authorization: Bearer <HS256 JWT>``; return its claims."""
    if not key:
        raise WebhookAuthError("HTTPSMS_WEBHOOK_SIGNING_KEY is not set")
    token = authorization.removeprefix("Bearer ").strip()
    try:
        header_b64, payload_b64, signature_b64 = token.split(".")
        header = json.loads(_b64url_decode(header_b64))
        claims = json.loads(_b64url_decode(payload_b64))
        signature = _b64url_decode(signature_b64)
    except (ValueError, json.JSONDecodeError) as exc:
        raise WebhookAuthError("Malformed token") from exc
    if header.get("alg") != "HS256":
        raise WebhookAuthError("Unexpected token algorithm")
    expected = hmac.new(key.encode(), f"{header_b64}.{payload_b64}".encode(), hashlib.sha256).digest()
    if not hmac.compare_digest(signature, expected):
        raise WebhookAuthError("Bad signature")
    now = time.time() if now is None else now
    if isinstance(claims.get("exp"), (int, float)) and now > claims["exp"] + JWT_LEEWAY_SECONDS:
        raise WebhookAuthError("Token expired")
    if isinstance(claims.get("nbf"), (int, float)) and now + JWT_LEEWAY_SECONDS < claims["nbf"]:
        raise WebhookAuthError("Token not yet valid")
    return claims


def sign_jwt(claims: dict, key: str) -> str:
    """Make a token the way httpSMS does (tests and the local simulator)."""
    def enc(obj: dict) -> str:
        return base64.urlsafe_b64encode(json.dumps(obj, separators=(",", ":")).encode()).rstrip(b"=").decode()

    head, body = enc({"alg": "HS256", "typ": "JWT"}), enc(claims)
    sig = hmac.new(key.encode(), f"{head}.{body}".encode(), hashlib.sha256).digest()
    return f"{head}.{body}.{base64.urlsafe_b64encode(sig).rstrip(b'=').decode()}"


def seen_before(event_id: Optional[str]) -> bool:
    """httpSMS retries a webhook on errors and time-outs; handle each event once."""
    if not event_id:
        return False
    with _lock:
        if event_id in _seen:
            return True
        _seen.append(event_id)
        return False


def _owner_matches(owner: Optional[str]) -> bool:
    """Events from another phone on the same httpSMS account are not ours."""
    mine = get_settings().httpsms_from.strip()
    if not mine or not owner:
        return True
    digits = lambda value: "".join(ch for ch in value if ch.isdigit())[-10:]  # noqa: E731
    return digits(owner) == digits(mine)


def parse_event(payload: dict) -> tuple[str, Optional[str], Optional[str], Optional[str]]:
    """(event type, event id, sender number, text) from a CloudEvents body."""
    data = payload.get("data") or {}
    event_type = str(payload.get("type") or "")
    if not _owner_matches(data.get("owner")):
        return "ignored", payload.get("id"), None, None
    return event_type, payload.get("id"), data.get("contact"), data.get("content")


def _cooldown_ok(phone: str) -> bool:
    window = max(0, get_settings().missed_call_cooldown_minutes) * 60
    now = time.time()
    key = contact_vault.phone_hash(phone)
    with _lock:
        last = _last_answer.get(key)
        if last is not None and now - last < window:
            return False
        _last_answer[key] = now
        return True


def can_call_back(phone: str) -> bool:
    """Twilio can ring this number: signed Twilio set up, and the number is on the test list
    (trial accounts reach verified numbers only) or the deployment is production."""
    s = get_settings()
    if not s.missed_call_callback or messaging.force_demo.get() or not messaging.twilio_configured():
        return False
    if not s.public_base_url.strip().startswith("https://"):
        return False
    if s.intake_callback_allowed_numbers.strip():
        return phone in intake_callback.allowed_numbers()
    return s.app_env.strip().lower() == "production"


def handle_missed_call(db: Session, raw_phone: str) -> str:
    """Answer a missed call: ``callback``, ``sms``, ``cooldown`` or ``ignored``."""
    try:
        phone = contact_vault.normalise_indian_mobile(raw_phone or "")
    except contact_vault.InvalidPhoneError:
        return "ignored"
    thread = contact_vault.phone_hash(phone)[:16]
    messaging.record("in", thread, contact_vault.mask(phone), "[missed call]", "missed_call", "received")
    if not _cooldown_ok(phone):
        return "cooldown"

    from app.api.voice import _ticket_for_caller

    grievance = _ticket_for_caller(db, phone)
    if can_call_back(phone):
        result = messaging.place_call(phone, "Missed-call callback: keypad menu")
        if result.ok:
            if grievance is not None:
                from app.models import AuditLog

                db.add(AuditLog(grievance_id=grievance.id, action="missed_call_callback", actor="system",
                                reason="Citizen gave a missed call; SANKET called back with the keypad menu."))
                db.commit()
            return "callback"
        logger.warning("Missed-call callback failed, answering by SMS: %s", result.error)

    if grievance is None:
        sms.send_plain(phone, SMS_HOW_TO_FILE)
    else:
        sess = whatsapp_bot._session(phone)
        sess["ticket"] = grievance.ticket_id
        sms.send_plain(phone, whatsapp_bot._status_text(db, grievance)
                       + "\nSTATUS = स्थिति · STOP = अपडेट बंद · कोई भी सवाल SMS करें")
    return "sms"


def handle_sms(db: Session, raw_phone: str, text: Optional[str]) -> Optional[str]:
    return whatsapp_bot.handle_message(db, raw_phone or "", text, channel="sms")


def reset_state() -> None:
    with _lock:
        _seen.clear()
        _last_answer.clear()
