"""Operations: is every complaint's loop closing?

- ``GET  /ops/loop-health``  overdue, escalated, awaiting the citizen, callbacks due, by channel.
- ``POST /ops/loop-sweep``   run the loop watchdog now. ``simulate_days`` (demo mode only)
  pretends that many days have passed, to show escalation and reminders in a live demo.
"""

from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.core.access import officer_identity, officer_key_configured
from app.core.config import get_settings
from app.core.db import get_db
from app.services import loop_watchdog

router = APIRouter(prefix="/ops", tags=["ops"])


@router.get("/whoami")
def whoami(request: Request) -> dict:
    """Which officer the sent key belongs to (named keys only); the console shows the name."""
    name = officer_identity(request) if officer_key_configured() else None
    return {"officer": name or None, "verified": bool(name), "keys_required": officer_key_configured()}


@router.get("/loop-health")
def loop_health(
    simulate_days: float = Query(0.0, ge=0.0, le=120.0),
    db: Session = Depends(get_db),
) -> dict:
    if simulate_days and not get_settings().demo_outbox:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "simulate_days is only allowed in demo mode")
    return loop_watchdog.loop_health(db, now=datetime.now(timezone.utc) + timedelta(days=simulate_days))


@router.post("/loop-sweep")
def loop_sweep(
    simulate_days: float = Query(0.0, ge=0.0, le=120.0),
    ticket: Optional[str] = Query(None, max_length=64, description="Sweep only this complaint"),
    db: Session = Depends(get_db),
) -> dict:
    if simulate_days and not get_settings().demo_outbox:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "simulate_days is only allowed in demo mode")
    return loop_watchdog.sweep(
        db, simulate_days=simulate_days, ticket_ids=[ticket] if ticket else None
    ).as_dict()
