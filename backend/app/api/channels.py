"""Citizen channels: OTP over WhatsApp, the WhatsApp webhook, and developer demo tools.

- ``GET  /track/{ticket}/channels``     what is available for this complaint (no PII)
- ``POST /track/{ticket}/otp``          send a one-time code to the citizen's WhatsApp
- ``POST /track/{ticket}/otp/verify``   check it; returns a 30-minute citizen token
- ``GET  /whatsapp/webhook``            Meta's subscription handshake
- ``POST /whatsapp/webhook``            inbound messages and delivery statuses
- ``GET  /dev/outbox`` · ``POST /dev/whatsapp/simulate`` · ``DELETE /dev/outbox``
  developer outbox and simulator (only while DEMO_OUTBOX is on)
"""

import hashlib
import hmac
import json
import logging
from datetime import datetime
from typing import Literal, Optional

from fastapi import (
    APIRouter, BackgroundTasks, Depends, File, Form, Header, HTTPException, Query, Request, Response, UploadFile, status,
)
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, aliased

from app.api.resolution import _get_by_ticket
from app.core.config import get_settings
from app.core.db import get_db, get_session_factory
from app.models import CitizenContact, Grievance, GrievanceStatusEnum, IntakeCallback
from app.services import contact_vault, intake_callback, messaging, otp, sms, whatsapp_bot
from app.services.phone_code import phone_code

logger = logging.getLogger(__name__)

router = APIRouter(tags=["channels"])


class ChannelsResponse(BaseModel):
    ticket_id: str
    phone_code: Optional[str]
    otp_required: bool
    whatsapp_live: bool
    sms_live: bool
    whatsapp_number: Optional[str]
    whatsapp_link: Optional[str]
    demo_outbox: bool
    linked_number: Optional[str]


class OtpRequest(BaseModel):
    phone: str = Field(..., min_length=10, max_length=20)
    consent: bool = False
    via: Literal["auto", "whatsapp", "sms"] = "auto"


class OtpSentResponse(BaseModel):
    sent_to: str
    transport: str
    expires_in: int


class OtpVerifyRequest(BaseModel):
    phone: str = Field(..., min_length=10, max_length=20)
    code: str = Field(..., min_length=4, max_length=8)


class OtpVerifyResponse(BaseModel):
    token: str
    expires_in: int
    phone: str
    updates_opt_in: bool


class LinkedComplaint(BaseModel):
    ticket_id: str
    status: GrievanceStatusEnum
    filed_at: datetime


class LinkedComplaintsResponse(BaseModel):
    phone: str
    items: list[LinkedComplaint]
    next_before: Optional[int] = None


def _otp_http(exc: otp.OtpError) -> HTTPException:
    headers = {"Retry-After": str(exc.retry_after)} if exc.retry_after else None
    return HTTPException(exc.status_code, exc.message, headers=headers)


@router.get("/track/{ticket_id}/channels", response_model=ChannelsResponse)
def channels(ticket_id: str, db: Session = Depends(get_db)) -> ChannelsResponse:
    grievance = _get_by_ticket(db, ticket_id)
    s = get_settings()
    digits = "".join(ch for ch in s.whatsapp_display_number if ch.isdigit())
    owner = contact_vault.owner_contact(db, grievance.id)
    return ChannelsResponse(
        ticket_id=grievance.ticket_id,
        phone_code=phone_code(grievance.ticket_id),
        otp_required=s.citizen_otp_required,
        whatsapp_live=messaging.whatsapp_configured(),
        sms_live=sms.sms_otp_ready(),
        whatsapp_number=s.whatsapp_display_number.strip() or None,
        whatsapp_link=(f"https://wa.me/{digits}?text=START%20{grievance.ticket_id}" if digits else None),
        demo_outbox=s.demo_outbox,
        linked_number=owner.phone_masked if owner else None,
    )


@router.get("/track/{ticket_id}/call-status")
def call_status(ticket_id: str, response: Response, db: Session = Depends(get_db)) -> dict[str, str | None]:
    grievance = _get_by_ticket(db, ticket_id)
    job = db.get(IntakeCallback, grievance.id)
    response.headers["Cache-Control"] = "private, no-store"
    return {"status": intake_callback.public_state(job) if job else None}


@router.post("/track/{ticket_id}/otp", response_model=OtpSentResponse)
def send_otp(ticket_id: str, payload: OtpRequest, db: Session = Depends(get_db)) -> OtpSentResponse:
    grievance = _get_by_ticket(db, ticket_id)
    try:
        sent = otp.request_code(db, grievance, payload.phone, payload.consent, payload.via)
    except otp.OtpError as exc:
        raise _otp_http(exc) from exc
    return OtpSentResponse(sent_to=sent.phone_masked, transport=sent.transport, expires_in=sent.expires_in)


@router.post("/track/{ticket_id}/otp/verify", response_model=OtpVerifyResponse)
def verify_otp(ticket_id: str, payload: OtpVerifyRequest, db: Session = Depends(get_db)) -> OtpVerifyResponse:
    grievance = _get_by_ticket(db, ticket_id)
    try:
        token, contact = otp.verify_code(db, grievance, payload.phone, payload.code)
    except otp.OtpError as exc:
        raise _otp_http(exc) from exc
    return OtpVerifyResponse(
        token=token,
        expires_in=otp.TOKEN_TTL_SECONDS,
        phone=contact.phone_masked,
        updates_opt_in=contact.updates_opt_in,
    )


@router.get("/track/{ticket_id}/linked", response_model=LinkedComplaintsResponse)
def linked_complaints(
    ticket_id: str,
    response: Response,
    before: Optional[int] = Query(default=None, gt=0),
    citizen_token: Optional[str] = Header(default=None, alias="X-Citizen-Token"),
    db: Session = Depends(get_db),
) -> LinkedComplaintsResponse:
    """List complaints owned by the verified number on this ticket."""
    response.headers["Cache-Control"] = "private, no-store"
    if not citizen_token:
        raise HTTPException(401, "Verify your mobile number to see linked complaints.")
    anchor = _get_by_ticket(db, ticket_id)
    phone_prefix = otp.token_phone_prefix(citizen_token, anchor.id)
    owner = contact_vault.owner_contact(db, anchor.id) if phone_prefix else None
    if not owner or not owner.verified or not hmac.compare_digest(owner.phone_hash[:16], phone_prefix):
        raise HTTPException(401, "Verify your mobile number to see linked complaints.")

    # Follow the same first-verified-owner rule as owner_contact, including older data.
    earlier = aliased(CitizenContact)
    earlier_owner = select(earlier.id).where(
        earlier.grievance_id == CitizenContact.grievance_id,
        earlier.verified.is_(True),
        earlier.id < CitizenContact.id,
    ).exists()
    page_size = 25
    query = (
        select(Grievance.id, Grievance.ticket_id, Grievance.status, Grievance.created_at)
        .join(CitizenContact, CitizenContact.grievance_id == Grievance.id)
        .where(CitizenContact.phone_hash == owner.phone_hash, CitizenContact.verified.is_(True), ~earlier_owner)
        .order_by(Grievance.id.desc())
        .limit(page_size + 1)
    )
    if before is not None:
        query = query.where(Grievance.id < before)
    rows = db.execute(query).all()
    return LinkedComplaintsResponse(
        phone=owner.phone_masked,
        items=[LinkedComplaint(ticket_id=row.ticket_id, status=row.status, filed_at=row.created_at)
               for row in rows[:page_size]],
        next_before=rows[page_size - 1].id if len(rows) > page_size else None,
    )


# ----------------------------------------------------------------------------- WhatsApp webhook
@router.get("/whatsapp/webhook")
def whatsapp_verify(
    mode: str = Query("", alias="hub.mode"),
    token: str = Query("", alias="hub.verify_token"),
    challenge: str = Query("", alias="hub.challenge"),
) -> Response:
    expected = get_settings().whatsapp_verify_token.strip()
    if mode == "subscribe" and expected and hmac.compare_digest(token, expected):
        return Response(content=challenge, media_type="text/plain")
    raise HTTPException(status.HTTP_403_FORBIDDEN, "Verification token mismatch")


def _process_inbound(messages: list[tuple[str, Optional[str], str]]) -> None:
    with get_session_factory()() as db:
        for sender, text, kind in messages:
            if kind == "audio":
                # A voice note: ``text`` carries the media id until it is transcribed.
                from app.services import voice_note

                heard = voice_note.from_whatsapp(text or "")
                if heard is not None and heard.normalized_transcript.strip():
                    whatsapp_bot.handle_message(db, sender, heard.normalized_transcript, "voice",
                                                voice_confidence=heard.confidence)
                    continue
                text = None
            whatsapp_bot.handle_message(db, sender, text, kind)


def _extract(payload: dict) -> tuple[list[tuple[str, Optional[str], str]], int]:
    """Inbound messages (sender, text, kind) and the number of status updates applied."""
    messages: list[tuple[str, Optional[str], str]] = []
    statuses = 0
    for entry in payload.get("entry") or []:
        for change in entry.get("changes") or []:
            value = change.get("value") or {}
            for st in value.get("statuses") or []:
                errors = st.get("errors") or []
                err = None
                if errors:
                    code = errors[0].get("code")
                    err = messaging._META_ERRORS.get(code) or errors[0].get("title")
                messaging.update_status(st.get("id", ""), st.get("status", ""), err)
                statuses += 1
            for msg in value.get("messages") or []:
                if whatsapp_bot.seen_before(msg.get("id")):
                    continue
                kind = msg.get("type", "")
                text = None
                if kind == "text":
                    text = (msg.get("text") or {}).get("body")
                elif kind == "button":
                    text, kind = (msg.get("button") or {}).get("text"), "text"
                elif kind == "interactive":
                    inter = msg.get("interactive") or {}
                    reply = inter.get("button_reply") or inter.get("list_reply") or {}
                    text, kind = reply.get("title"), "text"
                elif kind == "audio":
                    text = (msg.get("audio") or {}).get("id")  # transcribed after the 200 to Meta
                messages.append((msg.get("from", ""), text, kind))
    return messages, statuses


@router.post("/whatsapp/webhook")
async def whatsapp_inbound(request: Request, background: BackgroundTasks) -> dict:
    body = await request.body()
    secret = get_settings().whatsapp_app_secret.strip()
    if secret:
        expected = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(request.headers.get("x-hub-signature-256", ""), expected):
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Bad signature")
    try:
        payload = json.loads(body or b"{}")
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid JSON") from exc
    messages, statuses = _extract(payload)
    if messages:
        # Answer Meta at once; replies (which may call the LLM) are sent afterwards.
        background.add_task(_process_inbound, messages)
    return {"received": len(messages), "statuses": statuses}


# ----------------------------------------------------------------------------- developer tools
class SimulateRequest(BaseModel):
    phone: str = Field(..., min_length=10, max_length=20)
    text: str = Field(..., min_length=1, max_length=1000)


def _require_demo() -> None:
    if not get_settings().demo_outbox:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Developer outbox is off (DEMO_OUTBOX=false)")


def _thread_for(phone: Optional[str]) -> Optional[str]:
    if not phone:
        return None
    try:
        return contact_vault.phone_hash(contact_vault.normalise_indian_mobile(phone))[:16]
    except contact_vault.InvalidPhoneError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/dev/outbox")
def dev_outbox(phone: Optional[str] = None, limit: int = Query(100, ge=1, le=300)) -> dict:
    """Every message SANKET sent or received (demo mode only). Phone numbers are masked."""
    _require_demo()
    return {
        "whatsapp_live": messaging.whatsapp_configured(),
        "items": messaging.outbox(_thread_for(phone), limit),
    }


@router.delete("/dev/outbox")
def dev_outbox_clear() -> dict:
    _require_demo()
    messaging.clear_outbox()
    whatsapp_bot.reset_sessions()
    from app.services import linked_phone

    linked_phone.reset_state()
    sms.reset_daily_caps()
    from app.services import resolution_call

    resolution_call.reset_state()
    return {"cleared": True}


@router.post("/dev/whatsapp/simulate")
def dev_simulate(payload: SimulateRequest, db: Session = Depends(get_db)) -> dict:
    """Pretend a citizen sent a WhatsApp message. The reply goes to the outbox only."""
    _require_demo()
    thread = _thread_for(payload.phone)
    marker = messaging.force_demo.set(True)
    try:
        reply = whatsapp_bot.handle_message(db, payload.phone, payload.text)
    finally:
        messaging.force_demo.reset(marker)
    return {"reply": reply, "items": messaging.outbox(thread, 50)}


@router.post("/dev/whatsapp/voice")
async def dev_voice_note(
    phone: str = Form(..., min_length=10, max_length=20),
    audio: UploadFile = File(...),
    browser_transcript: str = Form("", max_length=2000),
    db: Session = Depends(get_db),
) -> dict:
    """Pretend a citizen sent a WhatsApp voice note (recorded in the browser). The audio goes
    through the same ASR as the real webhook; the reply goes to the outbox only. If the server
    has no ASR key, the browser's own speech recognition (sent alongside) stands in."""
    _require_demo()
    from app.services import voice_note

    data = await audio.read(voice_note.MAX_BYTES + 1)
    if len(data) > voice_note.MAX_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Voice note too long (max ~5 minutes).")
    heard = None
    try:
        heard = voice_note.transcribe(data, audio.content_type or "audio/webm")
    except Exception:  # noqa: BLE001 - shown to the citizen as "could not hear", like the webhook
        logger.warning("Demo voice note could not be transcribed", exc_info=True)
    via = "server" if heard is not None else None
    if heard is None and browser_transcript.strip():
        from app.services.asr import ASRResult
        from app.services.dialect_normaliser import normalise_dialect

        text = browser_transcript.strip()
        heard = ASRResult(raw_transcript=text, normalized_transcript=normalise_dialect(text).normalized_text,
                          confidence=0.8, provider="browser-speech", dialect_hint="hi")
        via = "browser"
    thread = _thread_for(phone)
    marker = messaging.force_demo.set(True)
    try:
        if heard is not None and heard.normalized_transcript.strip():
            reply = whatsapp_bot.handle_message(db, phone, heard.normalized_transcript, "voice",
                                                voice_confidence=heard.confidence)
        else:
            reply = whatsapp_bot.handle_message(db, phone, None, "audio")
    finally:
        messaging.force_demo.reset(marker)
    return {
        "reply": reply,
        "transcript": heard.normalized_transcript if heard else None,
        "confidence": heard.confidence if heard else None,
        "transcribed_by": via,
        "items": messaging.outbox(thread, 50),
    }
