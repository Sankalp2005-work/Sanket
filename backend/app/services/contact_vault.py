"""Citizens' phone numbers: normalised, hashed for lookup, encrypted at rest, masked for display.

Only Indian mobile numbers are accepted (+91, ten digits starting 6-9). The canonical form
is the WhatsApp ``wa_id`` style, ``91XXXXXXXXXX`` (no plus sign).
"""

import hashlib
import hmac
import logging
import re
import uuid
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Optional

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import AuditLog, CitizenContact, Grievance

logger = logging.getLogger(__name__)

# Version of the DPDP consent notice the citizen agreed to (GET /privacy/notice).
CONSENT_VERSION = "dpdp-notice-v1"
# Numbers given when the complaint was filed (form or helper). They claim the complaint
# until a verified number exists; see owner_contact.
FILING_CHANNELS = ("intake", "csc")
_DEV_KEY_FILE = Path(__file__).resolve().parents[3] / ".sanket" / "contact.key"


class InvalidPhoneError(ValueError):
    pass


def normalise_indian_mobile(raw: str) -> str:
    """'+91 98765-43210', '098765 43210', '919876543210' -> '919876543210'."""
    digits = re.sub(r"\D", "", raw or "")
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if len(digits) != 10 or digits[0] not in "6789":
        raise InvalidPhoneError("Enter a 10-digit Indian mobile number (starting 6, 7, 8 or 9).")
    return "91" + digits


def mask(phone: str) -> str:
    return f"+91 ******{phone[-4:]}"


@lru_cache
def _fernet_key() -> bytes:
    configured = get_settings().contact_encryption_key.strip()
    if configured:
        return configured.encode()
    try:
        if _DEV_KEY_FILE.exists():
            return _DEV_KEY_FILE.read_text(encoding="utf-8").strip().encode()
        _DEV_KEY_FILE.parent.mkdir(parents=True, exist_ok=True)
        key = Fernet.generate_key()
        _DEV_KEY_FILE.write_text(key.decode(), encoding="utf-8")
        logger.warning("CONTACT_ENCRYPTION_KEY not set; generated a development key in %s", _DEV_KEY_FILE)
        return key
    except OSError:
        logger.warning("Could not persist a development contact key; using a per-process key")
        return Fernet.generate_key()


def _hash_key() -> bytes:
    return hashlib.sha256(b"sanket-contact-hash:" + _fernet_key()).digest()


def phone_hash(phone: str) -> str:
    return hmac.new(_hash_key(), phone.encode(), hashlib.sha256).hexdigest()


def sign(data: str) -> str:
    """Keyed signature reused for OTP code hashes and citizen action tokens."""
    return hmac.new(_hash_key(), data.encode(), hashlib.sha256).hexdigest()


def encrypt(phone: str) -> str:
    return Fernet(_fernet_key()).encrypt(phone.encode()).decode()


def decrypt(token: str) -> Optional[str]:
    try:
        return Fernet(_fernet_key()).decrypt(token.encode()).decode()
    except InvalidToken:
        logger.error("A stored contact number could not be decrypted (key changed?)")
        return None


def owner_contact(db: Session, grievance_id: int) -> Optional[CitizenContact]:
    """The number that owns a complaint: other numbers cannot link to it or act on it.

    The first verified number owns it. Until one is verified, a number typed in when the
    complaint was filed (web form or CSC helper) holds the claim, so nobody else can take
    the complaint over before the citizen proves that number by OTP, message or call.
    """
    verified = db.execute(
        select(CitizenContact)
        .where(CitizenContact.grievance_id == grievance_id, CitizenContact.verified.is_(True))
        .order_by(CitizenContact.id)
        .limit(1)
    ).scalar_one_or_none()
    if verified is not None:
        return verified
    return db.execute(
        select(CitizenContact)
        .where(CitizenContact.grievance_id == grievance_id, CitizenContact.channel.in_(FILING_CHANNELS))
        .order_by(CitizenContact.id)
        .limit(1)
    ).scalar_one_or_none()


def get_contact(db: Session, grievance_id: int, phone: str) -> Optional[CitizenContact]:
    return db.execute(
        select(CitizenContact).where(
            CitizenContact.grievance_id == grievance_id, CitizenContact.phone_hash == phone_hash(phone)
        )
    ).scalar_one_or_none()


def link_contact(
    db: Session,
    grievance: Grievance,
    phone: str,
    *,
    channel: str,
    verified: bool,
    opt_in: bool,
) -> CitizenContact:
    """Attach a number to a complaint (idempotent). Commits."""
    contact = get_contact(db, grievance.id, phone)
    is_new = contact is None
    if contact is None:
        contact = CitizenContact(
            grievance_id=grievance.id,
            phone_hash=phone_hash(phone),
            phone_encrypted=encrypt(phone),
            phone_masked=mask(phone),
            channel=channel,
            verified=False,
            updates_opt_in=False,
            consent_version=CONSENT_VERSION,
        )
        db.add(contact)
    newly_verified = verified and not contact.verified
    contact.verified = contact.verified or verified
    if opt_in:
        contact.updates_opt_in = True
        contact.opted_out_at = None
        contact.consent_version = CONSENT_VERSION
    if is_new or newly_verified:
        db.add(
            AuditLog(
                grievance_id=grievance.id,
                action="citizen_contact_verified" if contact.verified else "citizen_contact_linked",
                actor="citizen",
                reason=(
                    f"Citizen linked a mobile number via {channel}"
                    + (" and proved they hold it" if contact.verified else "")
                    + (", opted in to status updates" if contact.updates_opt_in else "")
                    + ". The number is stored encrypted and is not shown here."
                ),
            )
        )
    db.commit()
    db.refresh(contact)
    return contact


def contacts_for_phone(db: Session, phone: str) -> list[CitizenContact]:
    """Complaints this number is linked to, newest first (opted-out ones included)."""
    return list(
        db.execute(
            select(CitizenContact)
            .where(CitizenContact.phone_hash == phone_hash(phone))
            .order_by(CitizenContact.id.desc())
        ).scalars()
    )


def subscribers(db: Session, grievance_id: int) -> list[CitizenContact]:
    return list(
        db.execute(
            select(CitizenContact).where(
                CitizenContact.grievance_id == grievance_id,
                CitizenContact.verified.is_(True),
                CitizenContact.updates_opt_in.is_(True),
                CitizenContact.opted_out_at.is_(None),
            )
        ).scalars()
    )


def opt_out(db: Session, phone: str) -> int:
    now = datetime.now(timezone.utc)
    count = 0
    for contact in contacts_for_phone(db, phone):
        if contact.opted_out_at is None and contact.updates_opt_in:
            contact.updates_opt_in = False
            contact.opted_out_at = now
            db.add(
                AuditLog(
                    grievance_id=contact.grievance_id,
                    action="citizen_opted_out",
                    actor="citizen",
                    reason="Citizen sent STOP: no more WhatsApp updates for this complaint.",
                )
            )
            count += 1
    db.commit()
    return count


# ----------------------------------------------------------------------------- DPDP erasure
ERASED = "erased"


def erase_contacts(db: Session, contacts: list[CitizenContact], why: str, actor: str = "citizen") -> int:
    """Delete the number itself (DPDP Act s.12 / retention), keep a trace that it existed.

    The ciphertext and the hash are destroyed, so the number cannot be recovered or matched
    again; the row stays so the audit trail and counts remain consistent. Commits.
    """
    now = datetime.now(timezone.utc)
    erased = 0
    for contact in contacts:
        if contact.channel == ERASED:
            continue
        contact.phone_encrypted = ""
        contact.phone_hash = f"{ERASED}-{uuid.uuid4().hex}"
        contact.phone_masked = ERASED
        contact.channel = ERASED
        contact.verified = False
        contact.updates_opt_in = False
        contact.opted_out_at = contact.opted_out_at or now
        db.add(
            AuditLog(
                grievance_id=contact.grievance_id,
                action="citizen_data_erased",
                actor=actor,
                reason=f"Mobile number deleted: {why}. The complaint text stays (it was redacted at intake).",
            )
        )
        erased += 1
    db.commit()
    return erased


def contacts_by_hash_prefix(db: Session, prefix: str) -> list[CitizenContact]:
    if not prefix or len(prefix) < 16:
        return []
    return list(
        db.execute(select(CitizenContact).where(CitizenContact.phone_hash.like(f"{prefix}%"))).scalars()
    )
