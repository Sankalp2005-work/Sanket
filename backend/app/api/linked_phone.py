"""Linked phone (httpSMS) webhook, status, and demo-mode simulators.

- ``POST /sms/httpsms/webhook``      SMS received and missed calls from the linked Android phone
- ``GET  /sms/linked-phone``          is a linked phone set up, and its public number (no secrets)
- ``POST /dev/sms/simulate``          pretend a citizen sent an SMS (demo mode; reply to outbox)
- ``POST /dev/missed-call/simulate``  pretend a citizen gave a missed call (demo mode)
"""

import json
import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db, get_session_factory
from app.services import contact_vault, linked_phone, messaging, sms

logger = logging.getLogger(__name__)

router = APIRouter(tags=["linked-phone"])


def _process(event_type: str, sender: str, text: str | None) -> None:
    with get_session_factory()() as db:
        if event_type == "message.call.missed":
            linked_phone.handle_missed_call(db, sender)
        else:
            linked_phone.handle_sms(db, sender, text)


@router.post("/sms/httpsms/webhook")
async def httpsms_webhook(request: Request, background: BackgroundTasks) -> dict:
    s = get_settings()
    try:
        linked_phone.verify_jwt(request.headers.get("authorization", ""), s.httpsms_webhook_signing_key.strip())
    except linked_phone.WebhookAuthError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, f"Webhook not authenticated: {exc}") from exc
    try:
        payload = json.loads(await request.body() or b"{}")
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid JSON") from exc
    if not isinstance(payload, dict):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Expected a JSON object")
    event_type, event_id, sender, text = linked_phone.parse_event(payload)
    if linked_phone.seen_before(event_id):
        return {"event": event_type, "handled": "duplicate"}
    if event_type in {"message.phone.received", "message.call.missed"} and sender:
        # Answer httpSMS at once (it waits 5 s); the reply may need the LLM.
        background.add_task(_process, event_type, sender, text)
        return {"event": event_type, "handled": "queued"}
    if event_type == "message.send.failed":
        messaging.update_status(str((payload.get("data") or {}).get("id") or ""), "failed",
                                "The linked phone could not send this SMS")
    elif event_type == "phone.heartbeat.offline":
        logger.warning("The linked phone is offline: SMS and missed calls will not reach SANKET")
    return {"event": event_type, "handled": "noted"}


@router.get("/sms/linked-phone")
def linked_phone_status() -> dict:
    """Shown on the home page and the demo pages: the number citizens can SMS or missed-call."""
    s = get_settings()
    live = sms.linked_phone_configured()
    return {
        "live": live,
        "number": s.httpsms_from.strip() if live else None,
        "missed_call_callback": live and s.missed_call_callback and messaging.twilio_configured(),
        "demo_outbox": s.demo_outbox,
    }


class SimulatedSms(BaseModel):
    phone: str = Field(..., min_length=10, max_length=20)
    text: str = Field(..., min_length=1, max_length=1000)


class SimulatedCall(BaseModel):
    phone: str = Field(..., min_length=10, max_length=20)


def _require_demo() -> None:
    if not get_settings().demo_outbox:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Developer outbox is off (DEMO_OUTBOX=false)")


def _thread(phone: str) -> str:
    try:
        return contact_vault.phone_hash(contact_vault.normalise_indian_mobile(phone))[:16]
    except contact_vault.InvalidPhoneError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc


@router.post("/dev/sms/simulate")
def simulate_sms(payload: SimulatedSms, db: Session = Depends(get_db)) -> dict:
    _require_demo()
    thread = _thread(payload.phone)
    marker = messaging.force_demo.set(True)
    try:
        reply = linked_phone.handle_sms(db, payload.phone, payload.text)
    finally:
        messaging.force_demo.reset(marker)
    return {"reply": reply, "items": messaging.outbox(thread, 50)}


@router.post("/dev/missed-call/simulate")
def simulate_missed_call(payload: SimulatedCall, db: Session = Depends(get_db)) -> dict:
    _require_demo()
    thread = _thread(payload.phone)
    marker = messaging.force_demo.set(True)
    try:
        outcome = linked_phone.handle_missed_call(db, payload.phone)
    finally:
        messaging.force_demo.reset(marker)
    return {"outcome": outcome, "items": messaging.outbox(thread, 50)}
