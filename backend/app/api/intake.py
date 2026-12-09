import asyncio
import logging
from pathlib import Path
from typing import Optional

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    UploadFile,
    status,
)
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models import AuditLog, Grievance, GrievanceStatusEnum, InputModeEnum
from app.models.schemas import FilingSource, GrievanceCreateResponse, TextGrievanceCreate, VoiceTranscriptCreate
from app.services.asr import ASRCallError, ASRClient, get_asr_client, transcribe_and_normalise_audio
from app.services import contact_vault, intake_callback, registration
from app.services.canonicaliser import run_canonicalisation_background
from app.services.contact_vault import InvalidPhoneError, normalise_indian_mobile
from app.services.dialect_normaliser import normalise_dialect
from app.services.pii_redactor import RedactionResult, redact
from app.services.ticket_id import detect_script_language, generate_ticket_id
from app.services.vision_tagger import (
    InvalidImageError,
    VisionCallError,
    VisionTaggerClient,
    get_vision_tagger_client,
    tag_civic_image,
)

router = APIRouter(prefix="/grievances", tags=["intake"])
logger = logging.getLogger(__name__)

MAX_MEDIA_BYTES = 10 * 1024 * 1024  # 10 MB hackathon limit
ALLOWED_AUDIO_EXTENSIONS = {".wav", ".mp3", ".ogg", ".webm", ".m4a"}
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def get_asr_dependency() -> ASRClient:
    return get_asr_client()


def get_vision_dependency() -> VisionTaggerClient:
    return get_vision_tagger_client()


def _persist_grievance_with_audit(
    db: Session,
    *,
    raw_text_redacted: str,
    input_mode: InputModeEnum,
    language: str,
    initial_status: GrievanceStatusEnum,
    created_reason: str,
    redaction: Optional[RedactionResult] = None,
    transcription_confidence: Optional[float] = None,
    evidence_tags: Optional[list[str]] = None,
    tag_confidence: Optional[float] = None,
    failure_audit_action: Optional[str] = None,
    failure_audit_reason: Optional[str] = None,
) -> Grievance:
    for _ in range(3):
        ticket_id = generate_ticket_id()
        grievance = Grievance(
            ticket_id=ticket_id,
            raw_text_redacted=raw_text_redacted,
            input_mode=input_mode,
            language=language,
            transcription_confidence=transcription_confidence,
            evidence_tags=evidence_tags,
            tag_confidence=tag_confidence,
            status=initial_status,
        )
        try:
            db.add(grievance)
            db.flush()

            db.add(
                AuditLog(
                    grievance_id=grievance.id,
                    action="created",
                    actor="citizen",
                    reason=created_reason,
                )
            )

            if redaction is not None:
                counts_summary = (
                    ", ".join(f"{k}={v}" for k, v in redaction.counts_by_type.items())
                    if redaction.counts_by_type
                    else "none"
                )
                db.add(
                    AuditLog(
                        grievance_id=grievance.id,
                        action="pii_redacted",
                        actor="pii_redactor",
                        reason=f"Pre-storage PII redaction executed ({counts_summary})",
                    )
                )

            if failure_audit_action and failure_audit_reason:
                db.add(
                    AuditLog(
                        grievance_id=grievance.id,
                        action=failure_audit_action,
                        actor="ai",
                        confidence_at_action=0.0,
                        reason=failure_audit_reason,
                    )
                )

            db.commit()
            db.refresh(grievance)
            return grievance
        except IntegrityError:
            db.rollback()

    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Failed to allocate a unique ticket ID; please retry.",
    )


def _filing_contact(
    raw_phone: Optional[str], consent: bool, callback_consent: bool = False
) -> Optional[str]:
    """Validate the optional mobile number sent with a multipart (photo/audio) filing."""
    if raw_phone is None or not raw_phone.strip():
        if callback_consent:
            raise HTTPException(422, "Enter a mobile number to request a filing call.")
        return None
    try:
        phone = normalise_indian_mobile(raw_phone)
    except InvalidPhoneError as exc:
        raise HTTPException(422, str(exc)) from exc
    if not consent:
        raise HTTPException(
            422,
            "Tick the consent box to get the receipt and updates on this number.",
        )
    return phone


FILING_SOURCES = {"web", "qr", "pwa"}


def _attach_contact(
    db: Session,
    response: GrievanceCreateResponse,
    phone: Optional[str],
    assisted: bool,
    source: Optional[str] = None,
    callback_consent: bool = False,
) -> GrievanceCreateResponse:
    """Record where the filing came from, link the number typed at filing (unverified) and
    send the receipt."""
    if source in FILING_SOURCES:
        db.add(AuditLog(grievance_id=response.grievance_id, action="filing_source", actor="citizen",
                        reason=f"source={source}"))
        db.commit()
    if not phone:
        return response
    grievance = db.get(Grievance, response.grievance_id)
    if grievance is None:
        return response
    channel = "csc" if assisted else "intake"
    contact = contact_vault.link_contact(db, grievance, phone, channel=channel, verified=False, opt_in=True)
    masked = contact.phone_masked
    if callback_consent:
        try:
            response.callback_status = intake_callback.enqueue(db, contact, phone)
        except SQLAlchemyError:
            db.rollback()
            response.callback_status = "unavailable"
            logger.warning("Could not queue filing callback for grievance %s", response.grievance_id)
    reg = registration.Registered(
        grievance=grievance,
        phone_code=response.phone_code,
        safety=bool(response.safety_alert),
        linked_masked=masked,
    )
    registration.send_receipt(phone, reg, verified=False, channel=channel)
    response.contact_linked = masked
    return response


@router.post(
    "/text",
    response_model=GrievanceCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
def submit_text_grievance(
    payload: TextGrievanceCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> GrievanceCreateResponse:
    """Persist a redacted text grievance and trigger async canonicalisation."""
    redaction = redact(payload.text)
    resolved_language = (
        detect_script_language(redaction.redacted_text)
        if not payload.language or payload.language == "auto"
        else payload.language
    )

    grievance = _persist_grievance_with_audit(
        db,
        raw_text_redacted=redaction.redacted_text,
        input_mode=InputModeEnum.text,
        language=resolved_language,
        initial_status=GrievanceStatusEnum.pending,
        created_reason="Text grievance submitted via intake portal",
        redaction=redaction,
    )
    background_tasks.add_task(run_canonicalisation_background, grievance.id)
    response = GrievanceCreateResponse(
        ticket_id=grievance.ticket_id,
        grievance_id=grievance.id,
        status=grievance.status.value,
        detected_language=grievance.language,
        redacted_text=grievance.raw_text_redacted,
    )
    return _attach_contact(db, response, payload.contact_phone, payload.assisted, payload.source, payload.callback_consent)


async def _submit_voice_grievance_impl(
    background_tasks: BackgroundTasks,
    audio: UploadFile = File(...),
    language_hint: str = Form("auto"),
    db: Session = Depends(get_db),
    asr_client: ASRClient = Depends(get_asr_dependency),
) -> GrievanceCreateResponse:
    """Transcribe voice audio, redact PII from transcript, and feed shared pipeline."""
    ext = Path(audio.filename or "").suffix.lower()
    if ext not in ALLOWED_AUDIO_EXTENSIONS:
        raise HTTPException(
            status_code=422,
            detail=f"Unsupported audio format '{ext}'. Allowed: {sorted(ALLOWED_AUDIO_EXTENSIONS)}",
        )

    audio_bytes = await audio.read()
    if not audio_bytes:
        raise HTTPException(
            status_code=422,
            detail="Uploaded audio file is empty.",
        )
    if len(audio_bytes) > MAX_MEDIA_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="Audio file exceeds 10 MB limit.",
        )

    normalized_hint = language_hint if language_hint in {"auto", "hi", "awadhi", "bhojpuri"} else "auto"

    try:
        asr_res = await asyncio.to_thread(
            transcribe_and_normalise_audio,
            audio_bytes=audio_bytes,
            filename=audio.filename or "voice.wav",
            language_hint=normalized_hint,
            asr_client=asr_client,
        )
    except ASRCallError as exc:
        reason = f"Voice transcription failed ({exc}); routed to human review queue."
        grievance = _persist_grievance_with_audit(
            db,
            raw_text_redacted="[VOICE_TRANSCRIPTION_FAILED — HUMAN AUDIO REVIEW REQUIRED]",
            input_mode=InputModeEnum.voice,
            language="hi" if normalized_hint == "auto" else normalized_hint,
            initial_status=GrievanceStatusEnum.abstained,
            created_reason="Voice grievance uploaded (transcription failed fallback)",
            transcription_confidence=0.0,
            failure_audit_action="abstained",
            failure_audit_reason=reason,
        )
        return GrievanceCreateResponse(
            ticket_id=grievance.ticket_id,
            grievance_id=grievance.id,
            status=grievance.status.value,
            detected_language=grievance.language,
            redacted_text=grievance.raw_text_redacted,
            transcription_confidence=0.0,
            abstention_reason=reason,
        )

    # Non-negotiable Phase 5 PII redaction on voice transcript
    redaction = redact(asr_res.normalized_transcript)
    resolved_lang = (
        detect_script_language(redaction.redacted_text)
        if normalized_hint == "auto"
        else normalized_hint
    )

    grievance = _persist_grievance_with_audit(
        db,
        raw_text_redacted=redaction.redacted_text,
        input_mode=InputModeEnum.voice,
        language=resolved_lang,
        initial_status=GrievanceStatusEnum.pending,
        created_reason=f"Voice grievance transcribed via {asr_res.provider} (conf={asr_res.confidence:.2f})",
        redaction=redaction,
        transcription_confidence=asr_res.confidence,
    )
    background_tasks.add_task(run_canonicalisation_background, grievance.id)
    return GrievanceCreateResponse(
        ticket_id=grievance.ticket_id,
        grievance_id=grievance.id,
        status=grievance.status.value,
        detected_language=grievance.language,
        redacted_text=grievance.raw_text_redacted,
        transcription_confidence=asr_res.confidence,
    )


@router.post(
    "/voice-transcript",
    response_model=GrievanceCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
def submit_voice_transcript(
    payload: VoiceTranscriptCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> GrievanceCreateResponse:
    """Voice complaint dictated in the browser and confirmed by the citizen.

    Works without any ASR key. The transcript then follows the voice pipeline: dialect
    normalisation, PII redaction, classification and the confidence gate. A recogniser
    confidence is kept only when the citizen submitted the transcript unchanged; a
    corrected transcript is the citizen's own text, so no ASR confidence applies.
    """
    norm = normalise_dialect(payload.transcript)
    redaction = redact(norm.normalized_text)
    language = (
        detect_script_language(redaction.redacted_text)
        if payload.language_hint == "auto"
        else payload.language_hint
    )
    confidence = (
        round(payload.confidence, 4)
        if payload.confidence and payload.confidence > 0 and not payload.edited
        else None
    )
    how = "corrected by the citizen" if payload.edited else "confirmed by the citizen"
    conf_note = f"conf={confidence:.2f}" if confidence is not None else "no recogniser confidence"
    grievance = _persist_grievance_with_audit(
        db,
        raw_text_redacted=redaction.redacted_text,
        input_mode=InputModeEnum.voice,
        language=language,
        initial_status=GrievanceStatusEnum.pending,
        created_reason=(
            f"Voice grievance dictated in the browser ({payload.engine[:64]}), transcript "
            f"{how} ({conf_note}"
            + (f"; dialect mappings: {', '.join(norm.applied_mappings)}" if norm.applied_mappings else "")
            + ")"
        ),
        redaction=redaction,
        transcription_confidence=confidence,
    )
    background_tasks.add_task(run_canonicalisation_background, grievance.id)
    response = GrievanceCreateResponse(
        ticket_id=grievance.ticket_id,
        grievance_id=grievance.id,
        status=grievance.status.value,
        detected_language=grievance.language,
        redacted_text=grievance.raw_text_redacted,
        transcription_confidence=confidence,
    )
    return _attach_contact(db, response, payload.contact_phone, payload.assisted, payload.source, payload.callback_consent)


async def _submit_photo_grievance_impl(
    background_tasks: BackgroundTasks,
    photo: UploadFile = File(...),
    caption: str = Form(""),
    db: Session = Depends(get_db),
    vision_client: VisionTaggerClient = Depends(get_vision_dependency),
) -> GrievanceCreateResponse:
    """Strip EXIF, extract civic evidence tags, redact caption, and feed shared pipeline."""
    ext = Path(photo.filename or "").suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise HTTPException(
            status_code=422,
            detail=f"Unsupported image format '{ext}'. Allowed: {sorted(ALLOWED_IMAGE_EXTENSIONS)}",
        )

    image_bytes = await photo.read()
    if not image_bytes:
        raise HTTPException(
            status_code=422,
            detail="Uploaded image file is empty.",
        )
    if len(image_bytes) > MAX_MEDIA_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="Image file exceeds 10 MB limit.",
        )

    trimmed_caption = caption.strip()
    if len(trimmed_caption) > 1000:
        raise HTTPException(
            status_code=422,
            detail="Optional caption must not exceed 1000 characters.",
        )

    redaction = redact(trimmed_caption) if trimmed_caption else None
    redacted_caption = redaction.redacted_text if redaction else ""

    try:
        vision_res = await asyncio.to_thread(
            tag_civic_image, image_bytes=image_bytes, vision_client=vision_client
        )
    except InvalidImageError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc
    except VisionCallError as exc:
        if redacted_caption:
            # The citizen described the problem: classify the caption like a text complaint.
            # No vision confidence is stored, so the gate judges the text alone; the photo
            # tagging failure is audited for the officer.
            grievance = _persist_grievance_with_audit(
                db,
                raw_text_redacted=redacted_caption,
                input_mode=InputModeEnum.photo,
                language=detect_script_language(redacted_caption),
                initial_status=GrievanceStatusEnum.pending,
                created_reason="Civic photo uploaded with caption (vision tagging unavailable)",
                redaction=redaction,
                evidence_tags=[],
                tag_confidence=None,
                failure_audit_action="vision_unavailable",
                failure_audit_reason=(
                    f"Image tagging unavailable ({exc}); classifying from the citizen's caption."
                ),
            )
            background_tasks.add_task(run_canonicalisation_background, grievance.id)
            return GrievanceCreateResponse(
                ticket_id=grievance.ticket_id,
                grievance_id=grievance.id,
                status=grievance.status.value,
                detected_language=grievance.language,
                redacted_text=grievance.raw_text_redacted,
                evidence_tags=[],
            )
        reason = f"Image vision tagging failed ({exc}); routed to human review queue."
        fallback_text = redacted_caption or "[IMAGE_TAGGING_FAILED — HUMAN VISUAL REVIEW REQUIRED]"
        grievance = _persist_grievance_with_audit(
            db,
            raw_text_redacted=fallback_text,
            input_mode=InputModeEnum.photo,
            language=detect_script_language(fallback_text) if redacted_caption else "hi",
            initial_status=GrievanceStatusEnum.abstained,
            created_reason="Civic photo uploaded (vision tagging failed fallback)",
            redaction=redaction,
            evidence_tags=[],
            tag_confidence=0.0,
            failure_audit_action="abstained",
            failure_audit_reason=reason,
        )
        return GrievanceCreateResponse(
            ticket_id=grievance.ticket_id,
            grievance_id=grievance.id,
            status=grievance.status.value,
            detected_language=grievance.language,
            redacted_text=grievance.raw_text_redacted,
            evidence_tags=[],
            tag_confidence=0.0,
            abstention_reason=reason,
        )

    combined_tags = [*vision_res.evidence_tags, *vision_res.visible_signage]
    stored_text = redacted_caption or (
        f"Civic photo evidence tags: {', '.join(combined_tags)}"
        if combined_tags
        else "Civic photo uploaded without caption."
    )
    resolved_lang = detect_script_language(stored_text)

    grievance = _persist_grievance_with_audit(
        db,
        raw_text_redacted=stored_text,
        input_mode=InputModeEnum.photo,
        language=resolved_lang,
        initial_status=GrievanceStatusEnum.pending,
        created_reason=f"Photo grievance tagged via {vision_res.model_version} (conf={vision_res.confidence:.2f})",
        redaction=redaction,
        evidence_tags=combined_tags,
        tag_confidence=vision_res.confidence,
    )
    background_tasks.add_task(run_canonicalisation_background, grievance.id)
    return GrievanceCreateResponse(
        ticket_id=grievance.ticket_id,
        grievance_id=grievance.id,
        status=grievance.status.value,
        detected_language=grievance.language,
        redacted_text=grievance.raw_text_redacted,
        evidence_tags=combined_tags,
        tag_confidence=vision_res.confidence,
    )


@router.post(
    "/voice",
    response_model=GrievanceCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def submit_voice_grievance(
    background_tasks: BackgroundTasks,
    audio: UploadFile = File(...),
    language_hint: str = Form("auto"),
    contact_phone: Optional[str] = Form(None),
    contact_consent: bool = Form(False),
    callback_consent: bool = Form(False),
    assisted: bool = Form(False),
    source: Optional[FilingSource] = Form(None),
    db: Session = Depends(get_db),
    asr_client: ASRClient = Depends(get_asr_dependency),
) -> GrievanceCreateResponse:
    """Transcribe voice audio, redact PII from transcript, and feed shared pipeline."""
    phone = _filing_contact(contact_phone, contact_consent, callback_consent)
    response = await _submit_voice_grievance_impl(
        background_tasks, audio=audio, language_hint=language_hint, db=db, asr_client=asr_client
    )
    return _attach_contact(db, response, phone, assisted, source, callback_consent)


@router.post(
    "/photo",
    response_model=GrievanceCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def submit_photo_grievance(
    background_tasks: BackgroundTasks,
    photo: UploadFile = File(...),
    caption: str = Form(""),
    contact_phone: Optional[str] = Form(None),
    contact_consent: bool = Form(False),
    callback_consent: bool = Form(False),
    assisted: bool = Form(False),
    source: Optional[FilingSource] = Form(None),
    db: Session = Depends(get_db),
    vision_client: VisionTaggerClient = Depends(get_vision_dependency),
) -> GrievanceCreateResponse:
    """Strip EXIF, extract civic evidence tags, redact caption, and feed shared pipeline."""
    phone = _filing_contact(contact_phone, contact_consent, callback_consent)
    response = await _submit_photo_grievance_impl(
        background_tasks, photo=photo, caption=caption, db=db, vision_client=vision_client
    )
    return _attach_contact(db, response, phone, assisted, source, callback_consent)
