"""Verification call: the moment an officer marks a complaint resolved, SANKET rings the citizen.

The call reads a fixed Hindi summary (department, how many days it took) and asks one
question: is it really fixed? The citizen answers by keypad (1 / 2) or by voice ("हाँ, ठीक
हो गया" / "नहीं, अभी भी…"). Yes closes the complaint and asks for a 1-5 rating. No reopens it
with the citizen's own words as the reason (a second "no" goes to a senior officer, as on
the web), and Sahayak stays on the line for questions. Nobody needs a smartphone or the web.

- Real calls go through Twilio when it is set up and the number may be dialled (trial
  allow-list, or production). Otherwise the call is "placed" in demo mode: it appears in the
  developer outbox and rings the browser phone at /demo/phone.
- One call per resolution. The call is bound to the complaint and the number by a signed
  token in its webhook URL; Twilio's request signature is checked as for every IVR step.
- Words spoken to the citizen are fixed templates; free text from the officer is never read out.
"""

from __future__ import annotations

import logging
import re
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_session_factory
from app.models import AuditLog, CitizenContact, Grievance
from app.models.grievance import GrievanceStatusEnum
from app.models.grievance_resolution import GrievanceResolution
from app.services import contact_vault, messaging

logger = logging.getLogger(__name__)

PATH = "/voice/twilio/resolution-check"
ACTION = "verification_call"

# ----------------------------------------------------------------------------- understanding answers
_NO = re.compile(
    r"(नहीं|नही|नाहीं|नाही|ना\b|मत|अभी भी|अब भी|वैसे ही|वैसा ही|बाकी|बचा|खराब|\bnahi|\bnahin|\bnhi\b|\bno\b|\bnot\b|"
    r"still|abhi bhi|ab bhi|waise hi|baaki|kharab)",
    re.IGNORECASE,
)
_YES = re.compile(
    r"(हाँ|हां|हा\b|जी|ठीक|सही|हो गया|हो गई|हो गइल|बन गया|बन गई|आ गया|आ गई|चालू|लग गया|धन्यवाद|शुक्रिया|"
    r"\bhaan|\bhan\b|\bha\b|\byes\b|\bji\b|theek|thik|sahi|ho gaya|ho gayi|ban gaya|aa gaya|chalu|done|fixed|thank)",
    re.IGNORECASE,
)
_REASON_WORDS = (
    ("no_site_visit", re.compile(r"(कोई नहीं आया|कोई आया ही नहीं|देखने नहीं|nobody came|koi nahi aaya|visit)", re.I)),
    ("partially_resolved", re.compile(r"(थोड़ा|आधा|आंशिक|कुछ हद|partly|partial|thoda|aadha)", re.I)),
    ("wrong_department", re.compile(r"(गलत विभाग|दूसरे विभाग|wrong department|galat vibhag)", re.I)),
)


def understand(digits: str, speech: str) -> Optional[str]:
    """'yes', 'no', 'ask' or None from a keypad press or a short spoken answer."""
    digits = (digits or "").strip()
    if digits in {"1", "2", "3"}:
        return {"1": "yes", "2": "no", "3": "ask"}[digits]
    text = (speech or "").strip()
    if not text:
        return None
    # "ठीक नहीं हुआ" is a no: a negation anywhere wins over a yes word.
    if _NO.search(text):
        return "no"
    if _YES.search(text):
        return "yes"
    return None


def reason_from_words(text: str) -> str:
    for reason, pattern in _REASON_WORDS:
        if pattern.search(text or ""):
            return reason
    return "not_resolved"


# ----------------------------------------------------------------------------- tokens and targets
def token(grievance_id: int, contact_id: int) -> str:
    return contact_vault.sign(f"rescall:{grievance_id}:{contact_id}")[:24]


def query(grievance_id: int, contact_id: int) -> str:
    return f"g={grievance_id}&c={contact_id}&k={token(grievance_id, contact_id)}"


def check_token(grievance_id: int, contact_id: int, given: str) -> bool:
    import hmac

    return bool(given) and hmac.compare_digest(given.encode(), token(grievance_id, contact_id).encode())


def _target(db: Session, grievance_id: int) -> Optional[CitizenContact]:
    """The complaint's owner number if it accepts updates, else the first subscriber."""
    owner = contact_vault.owner_contact(db, grievance_id)
    if owner is not None and owner.updates_opt_in and owner.opted_out_at is None:
        return owner
    subs = contact_vault.subscribers(db, grievance_id)
    return subs[0] if subs else None


def _latest_resolution(db: Session, grievance_id: int) -> Optional[GrievanceResolution]:
    return db.execute(
        select(GrievanceResolution).where(GrievanceResolution.grievance_id == grievance_id)
        .order_by(GrievanceResolution.id.desc()).limit(1)
    ).scalar_one_or_none()


def _already_called(db: Session, grievance_id: int, since: datetime) -> bool:
    rows = db.execute(
        select(AuditLog).where(AuditLog.grievance_id == grievance_id, AuditLog.action == ACTION)
    ).scalars()
    for row in rows:
        at = row.created_at if row.created_at.tzinfo else row.created_at.replace(tzinfo=timezone.utc)
        if at >= since:
            return True
    return False


def can_dial(phone: str) -> bool:
    """A real Twilio call is allowed: Twilio set up, https webhooks, and the number is on the
    pilot allow-list (trial accounts ring verified numbers only) or this is production."""
    s = get_settings()
    if messaging.force_demo.get() or not messaging.twilio_configured():
        return False
    if not s.public_base_url.strip().startswith("https://"):
        return False
    if s.intake_callback_allowed_numbers.strip():
        from app.services import intake_callback

        return phone in intake_callback.allowed_numbers()
    return s.app_env.strip().lower() == "production"


# ----------------------------------------------------------------------------- demo ringing
@dataclass
class DemoRing:
    grievance_id: int
    ticket_id: str
    phone: str
    path: str
    at: float


_ringing: dict[str, DemoRing] = {}
_lock = threading.Lock()
RING_SECONDS = 600


def pending_ring(phone: str) -> Optional[DemoRing]:
    """A demo verification call waiting for the browser phone with this number (not consumed)."""
    with _lock:
        ring = _ringing.get(phone)
        if ring and time.time() - ring.at > RING_SECONDS:
            _ringing.pop(phone, None)
            return None
        return ring


def answer_ring(phone: str) -> Optional[DemoRing]:
    with _lock:
        return _ringing.pop(phone, None)


def reset_state() -> None:
    with _lock:
        _ringing.clear()


# ----------------------------------------------------------------------------- placing the call
def place(db: Session, grievance_id: int) -> str:
    """Ring the citizen about the latest resolution: 'twilio', 'demo', or why not."""
    s = get_settings()
    if not s.resolution_call_enabled:
        return "disabled"
    grievance = db.get(Grievance, grievance_id)
    if grievance is None or grievance.status != GrievanceStatusEnum.resolved:
        return "not_resolved"
    resolution = _latest_resolution(db, grievance_id)
    if resolution is None or resolution.citizen_satisfied is not None:
        return "no_open_resolution"
    since = resolution.created_at if resolution.created_at.tzinfo else resolution.created_at.replace(tzinfo=timezone.utc)
    if _already_called(db, grievance_id, since):
        return "already_called"
    contact = _target(db, grievance_id)
    phone = contact_vault.decrypt(contact.phone_encrypted) if contact else None
    if contact is None or not phone:
        return "no_number"

    path = f"{PATH}?{query(grievance_id, contact.id)}"
    purpose = f"Verification call for {grievance.ticket_id}: is it fixed? Keypad or voice"
    real = can_dial(phone)
    token_ = messaging.force_demo.set(not real) if not real else None
    try:
        result = messaging.place_call(phone, purpose, path=path, status_path=f"{PATH}/status?{query(grievance_id, contact.id)}"
                                      if real else None)
    finally:
        if token_ is not None:
            messaging.force_demo.reset(token_)
    how = "twilio" if real else "demo"
    if not real:
        with _lock:
            _ringing[phone] = DemoRing(grievance_id, grievance.ticket_id, phone, path, time.time())
    db.add(AuditLog(
        grievance_id=grievance_id, action=ACTION, actor="sanket",
        reason=(f"Verification call to {contact_vault.mask(phone)} "
                + ("placed through Twilio" if real else "placed in demo mode (browser phone)")
                + ("" if result.ok else f" but failed: {result.error}")
                + ". The citizen is asked by keypad or voice whether the problem is really fixed."),
    ))
    db.commit()
    return how if result.ok else "failed"


def start(grievance_id: int) -> None:
    """Place the call without holding up the officer's request (inline when MESSAGING_SYNC)."""

    def run() -> None:
        try:
            with get_session_factory()() as db:
                outcome = place(db, grievance_id)
                logger.info("Verification call for grievance %s: %s", grievance_id, outcome)
        except Exception:  # noqa: BLE001 - the call must never fail the resolution
            logger.warning("Verification call failed for grievance %s", grievance_id, exc_info=True)

    if get_settings().messaging_sync:
        run()
    else:
        threading.Thread(target=run, name="verification-call", daemon=True).start()


def days_taken(grievance: Grievance, now: Optional[datetime] = None) -> int:
    now = now or datetime.now(timezone.utc)
    created = grievance.created_at if grievance.created_at.tzinfo else grievance.created_at.replace(tzinfo=timezone.utc)
    return max(0, (now - created).days)
