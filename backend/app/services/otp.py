"""One-time codes sent over WhatsApp or SMS, and the short-lived token a verified citizen gets.

Which channel carries the code: the citizen may ask for one (``via``). Otherwise WhatsApp
when it is live, else SMS when a DLT OTP template is set, else the demo outbox. If the
WhatsApp send fails (for example the number has never messaged us) and SMS is ready, the
same code goes by SMS, so a citizen without WhatsApp is never locked out of the loop.

Codes are 6 digits, valid 5 minutes, 3 tries, one new code per 30 seconds and at most 5 per
number per day. Only a keyed hash of the code is stored. A correct code proves the citizen
holds the number; the first verified number then owns the complaint (others cannot act).
"""

import base64
import hmac
import json
import secrets
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import CitizenContact, Grievance, OtpChallenge
from app.services import contact_vault, messaging, sms

CODE_TTL = timedelta(minutes=5)
MAX_ATTEMPTS = 3
RESEND_COOLDOWN_SECONDS = 30
MAX_PER_DAY = 5
TOKEN_TTL_SECONDS = 30 * 60


class OtpError(Exception):
    def __init__(self, message: str, status_code: int = 400, retry_after: Optional[int] = None):
        super().__init__(message)
        self.message, self.status_code, self.retry_after = message, status_code, retry_after


@dataclass
class OtpSent:
    phone_masked: str
    transport: str
    expires_in: int


def _code_hash(grievance_id: int, phash: str, code: str) -> str:
    return contact_vault.sign(f"otp:{grievance_id}:{phash}:{code}")


def _check_owner(db: Session, grievance: Grievance, phash: str) -> None:
    owner = contact_vault.owner_contact(db, grievance.id)
    if owner is not None and owner.phone_hash != phash:
        raise OtpError(
            f"This complaint is already linked to the number ending {owner.phone_masked[-4:]}. "
            "Use that number.",
            status_code=403,
        )


def issue_code(db: Session, grievance: Grievance, phone: str) -> tuple[str, OtpChallenge]:
    """Create a challenge (rate limited) and return the clear code to send. Commits."""
    phash = contact_vault.phone_hash(phone)
    _check_owner(db, grievance, phash)
    now = datetime.now(timezone.utc)
    last = db.execute(
        select(OtpChallenge)
        .where(OtpChallenge.grievance_id == grievance.id, OtpChallenge.phone_hash == phash)
        .order_by(OtpChallenge.id.desc()).limit(1)
    ).scalar_one_or_none()
    if last is not None:
        created = last.created_at if last.created_at.tzinfo else last.created_at.replace(tzinfo=timezone.utc)
        wait = RESEND_COOLDOWN_SECONDS - int((now - created).total_seconds())
        if wait > 0:
            raise OtpError(f"Please wait {wait} seconds before asking for a new code.", 429, wait)
    today = db.execute(
        select(func.count(OtpChallenge.id)).where(
            OtpChallenge.phone_hash == phash, OtpChallenge.created_at >= now - timedelta(days=1)
        )
    ).scalar_one()
    if today >= MAX_PER_DAY:
        raise OtpError("Too many codes for this number today. Try again tomorrow.", 429, 3600)

    code = f"{secrets.randbelow(10**6):06d}"
    challenge = OtpChallenge(
        grievance_id=grievance.id,
        phone_hash=phash,
        code_hash=_code_hash(grievance.id, phash, code),
        expires_at=now + CODE_TTL,
        created_at=now,
    )
    db.add(challenge)
    db.commit()
    return code, challenge


VIA_CHOICES = ("auto", "whatsapp", "sms")


def _senders(via: str) -> list[str]:
    """Channels to try, in order, for this request."""
    wa_live = messaging.whatsapp_configured()
    sms_live = sms.sms_otp_ready()
    if via == "sms":
        return ["sms"]
    if via == "whatsapp":
        return ["whatsapp", "sms"] if sms_live else ["whatsapp"]
    if wa_live:
        return ["whatsapp", "sms"] if sms_live else ["whatsapp"]
    if sms_live:
        return ["sms"]
    return ["whatsapp"]  # nothing live: the demo outbox (WhatsApp simulator) shows the code


def available_channels() -> dict[str, bool]:
    return {"whatsapp": messaging.whatsapp_configured(), "sms": sms.sms_otp_ready()}


def request_code(
    db: Session, grievance: Grievance, raw_phone: str, consent: bool, via: str = "auto"
) -> OtpSent:
    if not consent:
        raise OtpError("Please agree to receive messages about this complaint on WhatsApp or SMS.", 422)
    if via not in VIA_CHOICES:
        raise OtpError("via must be auto, whatsapp or sms.", 422)
    try:
        phone = contact_vault.normalise_indian_mobile(raw_phone)
    except contact_vault.InvalidPhoneError as exc:
        raise OtpError(str(exc), 422) from exc
    code, _ = issue_code(db, grievance, phone)
    senders = _senders(via)
    # Record the consent now; the number counts as verified only after the code matches.
    contact_vault.link_contact(db, grievance, phone, channel=senders[0], verified=False, opt_in=False)
    errors: list[str] = []
    for sender in senders:
        if sender == "sms":
            result = sms.send_otp(phone, grievance.ticket_id, code)
        else:
            result = messaging.send_otp(phone, code, grievance.ticket_id)
        if result.ok:
            return OtpSent(contact_vault.mask(phone), result.transport, int(CODE_TTL.total_seconds()))
        errors.append(result.error or f"{sender} failed")
    raise OtpError("The code could not be sent: " + "; ".join(errors), 502)


def verify_code(db: Session, grievance: Grievance, raw_phone: str, code: str) -> tuple[str, CitizenContact]:
    """Check a code. Returns (action token, contact). Commits."""
    try:
        phone = contact_vault.normalise_indian_mobile(raw_phone)
    except contact_vault.InvalidPhoneError as exc:
        raise OtpError(str(exc), 422) from exc
    phash = contact_vault.phone_hash(phone)
    _check_owner(db, grievance, phash)
    now = datetime.now(timezone.utc)
    challenge = db.execute(
        select(OtpChallenge)
        .where(
            OtpChallenge.grievance_id == grievance.id,
            OtpChallenge.phone_hash == phash,
            OtpChallenge.consumed_at.is_(None),
        )
        .order_by(OtpChallenge.id.desc()).limit(1)
    ).scalar_one_or_none()
    if challenge is None:
        raise OtpError("No code was sent to this number. Ask for a new code.", 400)
    expires = challenge.expires_at if challenge.expires_at.tzinfo else challenge.expires_at.replace(tzinfo=timezone.utc)
    if expires < now:
        raise OtpError("This code has expired. Ask for a new code.", 400)
    if challenge.attempts >= MAX_ATTEMPTS:
        raise OtpError("Too many wrong tries. Ask for a new code.", 429)
    challenge.attempts += 1
    expected = _code_hash(grievance.id, phash, (code or "").strip())
    if not hmac.compare_digest(expected, challenge.code_hash):
        db.commit()
        left = MAX_ATTEMPTS - challenge.attempts
        raise OtpError(f"Wrong code. {left} tries left." if left else "Wrong code. Ask for a new code.", 400)
    challenge.consumed_at = now
    db.commit()
    contact = contact_vault.link_contact(db, grievance, phone, channel="whatsapp", verified=True, opt_in=True)
    return make_token(grievance.id, phash), contact


# ----------------------------------------------------------------------------- action tokens
def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def make_token(grievance_id: int, phash: str, ttl: int = TOKEN_TTL_SECONDS) -> str:
    body = _b64(json.dumps({"g": grievance_id, "p": phash[:16], "e": int(time.time()) + ttl}).encode())
    return f"{body}.{contact_vault.sign('token:' + body)[:32]}"


def check_token(token: Optional[str], grievance_id: int) -> bool:
    if not token or "." not in token:
        return False
    body, sig = token.rsplit(".", 1)
    if not hmac.compare_digest(sig, contact_vault.sign("token:" + body)[:32]):
        return False
    try:
        data = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
    except (ValueError, TypeError):
        return False
    return data.get("g") == grievance_id and int(data.get("e", 0)) > time.time()


def token_phone_prefix(token: Optional[str], grievance_id: int) -> Optional[str]:
    """The (hashed) number a valid token was issued to: the first 16 hex of its phone hash."""
    if not check_token(token, grievance_id):
        return None
    body = token.rsplit(".", 1)[0]
    data = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
    return data.get("p")
