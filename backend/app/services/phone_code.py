"""Phone code: the ticket number as digits only, so it can be typed on a phone keypad (IVR).

SANKET-2026-A3F9C1 -> 10746305 (the hexadecimal suffix read as a number).
SANKET-2026-00572  -> 00572     (all-digit suffixes are used as they are).
"""

import re
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Grievance

_TICKET_RE = re.compile(r"^SANKET-\d{4}-([0-9A-F]{4,8})$")
TICKET_IN_TEXT_RE = re.compile(r"SANKET[-\s]?(\d{4})[-\s]?([0-9A-Za-z]{4,8})", re.IGNORECASE)


def phone_code(ticket_id: str) -> Optional[str]:
    match = _TICKET_RE.match((ticket_id or "").strip().upper())
    if not match:
        return None
    suffix = match.group(1)
    return suffix if suffix.isdigit() else str(int(suffix, 16))


def find_by_phone_code(db: Session, digits: str) -> Optional[Grievance]:
    digits = re.sub(r"\D", "", digits or "")
    if not digits or len(digits) > 10:
        return None
    candidates = [digits]
    value = int(digits)
    if value < 16**8:
        as_hex = f"{value:06X}"
        if not as_hex.isdigit():  # all-digit suffixes are already covered by `digits`
            candidates.append(as_hex)
    for suffix in candidates:
        grievance = db.execute(
            select(Grievance).where(Grievance.ticket_id.like(f"SANKET-%-{suffix}"))
        ).scalars().first()
        if grievance is not None and phone_code(grievance.ticket_id) == digits:
            return grievance
    return None


def find_ticket_in_text(db: Session, text: str) -> Optional[Grievance]:
    """A ticket number (SANKET-2026-XXXXXX) or a bare phone code inside a message."""
    match = TICKET_IN_TEXT_RE.search(text or "")
    if match:
        ticket = f"SANKET-{match.group(1)}-{match.group(2).upper()}"
        found = db.execute(select(Grievance).where(Grievance.ticket_id == ticket)).scalar_one_or_none()
        if found is not None:
            return found
    for digits in re.findall(r"\b\d{4,10}\b", text or ""):
        found = find_by_phone_code(db, digits)
        if found is not None:
            return found
    return None
