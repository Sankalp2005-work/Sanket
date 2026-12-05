from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models import AuditLog, Grievance, GrievanceStatusEnum, InputModeEnum
from app.models.schemas import GrievanceCreateResponse, TextGrievanceCreate
from app.services.canonicaliser import run_canonicalisation_background
from app.services.pii_redactor import redact
from app.services.ticket_id import detect_script_language, generate_ticket_id

router = APIRouter(prefix="/grievances", tags=["intake"])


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
    """Persist a text grievance with status='pending' and an immutable 'created' audit log."""
    redaction = redact(payload.text)
    resolved_language = (
        detect_script_language(redaction.redacted_text)
        if not payload.language or payload.language == "auto"
        else payload.language
    )

    for _ in range(3):
        ticket_id = generate_ticket_id()
        grievance = Grievance(
            ticket_id=ticket_id,
            raw_text_redacted=redaction.redacted_text,
            input_mode=InputModeEnum.text,
            language=resolved_language,
            status=GrievanceStatusEnum.pending,
        )
        try:
            db.add(grievance)
            db.flush()

            created_audit = AuditLog(
                grievance_id=grievance.id,
                action="created",
                actor="citizen",
                reason="Text grievance submitted via intake portal",
            )
            counts_summary = (
                ", ".join(f"{k}={v}" for k, v in redaction.counts_by_type.items())
                if redaction.counts_by_type
                else "none"
            )
            pii_audit = AuditLog(
                grievance_id=grievance.id,
                action="pii_redacted",
                actor="pii_redactor",
                reason=f"Pre-storage PII redaction executed ({counts_summary})",
            )
            db.add(created_audit)
            db.add(pii_audit)
            db.commit()
            db.refresh(grievance)
            background_tasks.add_task(run_canonicalisation_background, grievance.id)
            return GrievanceCreateResponse(
                ticket_id=grievance.ticket_id,
                grievance_id=grievance.id,
                status=grievance.status.value,
                detected_language=grievance.language,
            )
        except IntegrityError:
            db.rollback()

    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Failed to allocate a unique ticket ID; please retry.",
    )
