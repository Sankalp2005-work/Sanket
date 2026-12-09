"""Durable, consented callback for a complaint filed on the web."""

import asyncio
import logging
import re
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

from sqlalchemy import select, text, update
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings, is_configured_key
from app.core.db import get_session_factory
from app.models import AuditLog, CitizenContact, IntakeCallback
from app.services import contact_vault, messaging

logger = logging.getLogger(__name__)
PATH = "/voice/twilio/intake-callback"
CALL_SID = re.compile(r"CA[0-9a-fA-F]{32}\Z")
FINAL_STATES = frozenset({"completed", "busy", "no-answer", "failed", "canceled"})
PROVIDER_STATES = {"queued": 1, "initiated": 2, "ringing": 3, "in-progress": 4,
                   **dict.fromkeys(FINAL_STATES, 5)}
RECIPIENT_COOLDOWN = timedelta(minutes=15)
QUEUE_LIFETIME = timedelta(minutes=5)
DISPATCH_DEADLINE = timedelta(minutes=5)


def allowed_numbers(settings: Settings | None = None) -> frozenset[str]:
    numbers = (settings or get_settings()).intake_callback_allowed_numbers
    try:
        return frozenset(contact_vault.normalise_indian_mobile(item) for item in numbers.split(",") if item.strip())
    except contact_vault.InvalidPhoneError:
        return frozenset()


def ready(settings: Settings | None = None) -> bool:
    s = settings or get_settings()
    try:
        base = urlsplit(s.public_base_url.strip())
    except ValueError:
        return False
    return bool(
        s.intake_callback_enabled and s.twilio_validate_signature
        and is_configured_key(s.twilio_auth_token) and re.fullmatch(r"AC[0-9a-fA-F]{32}", s.twilio_account_sid.strip())
        and re.fullmatch(r"\+[1-9]\d{7,14}", s.twilio_from_number.strip()) and not s.twilio_from_number.strip().startswith("+91")
        and base.scheme == "https" and base.hostname and base.hostname != "localhost"
        and not (base.query or base.fragment or base.username or base.password)
        and (allowed_numbers(s) if s.intake_callback_allowed_numbers.strip() else s.app_env.strip().lower() == "production")
    )


def can_call(phone: str) -> bool:
    if not ready() or messaging.force_demo.get():
        return False
    if get_settings().intake_callback_allowed_numbers.strip():
        return phone in allowed_numbers()
    return True


def enqueue(db: Session, contact: CitizenContact, phone: str) -> str:
    if not can_call(phone):
        return "unavailable"
    # Serialize duplicate requests for the same number, including across API workers.
    lock_key = int.from_bytes(bytes.fromhex(contact.phone_hash[:16]), "big", signed=True)
    db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": lock_key})
    old = db.get(IntakeCallback, contact.grievance_id)
    if old is not None:
        state = public_state(old)
        db.commit()
        return state
    recent = db.scalar(
        select(IntakeCallback.grievance_id).join(CitizenContact, IntakeCallback.contact_id == CitizenContact.id)
        .where(CitizenContact.phone_hash == contact.phone_hash,
               IntakeCallback.requested_at >= datetime.now(timezone.utc) - RECIPIENT_COOLDOWN).limit(1)
    )
    if recent is not None:
        db.commit()
        return "limited"
    db.add(IntakeCallback(grievance_id=contact.grievance_id, contact_id=contact.id, state="pending"))
    db.commit()
    return "pending"


def public_state(job: IntakeCallback) -> str:
    return "verified" if job.verified_at else job.state


def _recipient(db: Session, job: IntakeCallback) -> CitizenContact | None:
    contact = db.get(CitizenContact, job.contact_id)
    if (not contact or contact.channel == contact_vault.ERASED or not contact.updates_opt_in
            or contact.opted_out_at is not None):
        return None
    return contact


def dispatch_one() -> bool:
    """Claim a queued call before contacting Twilio. Ambiguous sends are never retried."""
    if not ready():
        return False
    now = datetime.now(timezone.utc)
    with get_session_factory()() as db:
        db.execute(update(IntakeCallback).where(
            IntakeCallback.state.in_(("dispatching", "queued", "initiated", "ringing", "in-progress")),
            IntakeCallback.dispatched_at < now - DISPATCH_DEADLINE,
        ).values(state="unknown"))
        job = db.scalar(select(IntakeCallback).where(IntakeCallback.state == "pending")
                        .order_by(IntakeCallback.requested_at, IntakeCallback.grievance_id)
                        .limit(1).with_for_update(skip_locked=True))
        if job is None:
            db.commit()
            return False
        contact = _recipient(db, job)
        phone = contact_vault.decrypt(contact.phone_encrypted) if contact else None
        if not phone or not can_call(phone) or job.requested_at < now - QUEUE_LIFETIME:
            job.state = "canceled"
            db.commit()
            return True
        grievance_id = job.grievance_id
        job.state = "dispatching"
        job.dispatched_at = now
        db.commit()

    result = messaging.place_call(phone, "Consented filing acknowledgement", path=f"{PATH}?id={grievance_id}",
                                  status_path=f"{PATH}/status?id={grievance_id}")
    with get_session_factory()() as db:
        job = db.get(IntakeCallback, grievance_id, with_for_update=True)
        # The signed webhook can arrive before the create-call HTTP response.
        if job is not None and job.state == "dispatching":
            if result.ok and result.transport == "twilio_voice" and CALL_SID.fullmatch(result.message_id or ""):
                job.call_sid = result.message_id
                job.state = "queued"
            else:
                job.state = "unknown" if result.extra.get("outcome_unknown") or result.ok else "failed"
        db.commit()
    return True


async def run() -> None:
    while True:
        try:
            if await asyncio.to_thread(dispatch_one):
                continue
        except Exception:
            logger.warning("Could not process queued filing callbacks")
        await asyncio.sleep(2)


def match_call(db: Session, grievance_id: int, form: dict[str, str]) -> IntakeCallback | None:
    """Bind an authenticated carrier request to its claimed call and recipient."""
    s = get_settings()
    sid = form.get("CallSid", "")
    if form.get("AccountSid") != s.twilio_account_sid.strip() or not CALL_SID.fullmatch(sid):
        return None
    job = db.get(IntakeCallback, grievance_id, with_for_update=True)
    if job is None or job.dispatched_at is None or (job.call_sid and job.call_sid != sid):
        return None
    try:
        phone = contact_vault.normalise_indian_mobile(form.get("To", ""))
    except contact_vault.InvalidPhoneError:
        return None
    contact = db.get(CitizenContact, job.contact_id)
    if contact is None or contact.phone_hash != contact_vault.phone_hash(phone):
        return None
    job.call_sid = sid
    return job


def update_status(job: IntakeCallback, state: str) -> None:
    if job.state not in FINAL_STATES and PROVIDER_STATES.get(state, 0) > PROVIDER_STATES.get(job.state, 0):
        job.state = state


def verify_keypress(db: Session, job: IntakeCallback) -> bool:
    contact = _recipient(db, job)
    if contact is None:
        return False
    owner = contact_vault.owner_contact(db, job.grievance_id)
    if owner is None or owner.id != contact.id or (job.state in FINAL_STATES and job.state != "completed"):
        return False
    if job.verified_at is None:
        job.verified_at = datetime.now(timezone.utc)
        contact.verified = True
        db.add(AuditLog(grievance_id=job.grievance_id, action="filing_call_verified", actor="citizen",
                        reason="Citizen acknowledged the call with the phone keypad."))
    db.commit()
    return True
