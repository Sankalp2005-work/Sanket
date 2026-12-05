from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models import AuditLog, Grievance, GrievanceStatusEnum
from app.models.schemas import GrievanceDetailResponse

router = APIRouter(prefix="/grievances", tags=["grievances"])


@router.get("/{grievance_id}", response_model=GrievanceDetailResponse)
def get_grievance(
    grievance_id: int,
    db: Session = Depends(get_db),
) -> GrievanceDetailResponse:
    """Retrieve a stored grievance by ID, including extracted fields and confidences."""
    grievance = db.get(Grievance, grievance_id)
    if grievance is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Grievance {grievance_id} not found",
        )

    conf_map = {
        fc.field_name: fc.confidence_value for fc in grievance.field_confidences
    }
    if grievance.status == GrievanceStatusEnum.abstained and grievance.department_id is None:
        stage = "needs_manual_classification"
    elif grievance.department_id is not None:
        stage = "canonicalised"
    else:
        stage = "processing"

    latest_decision_audit = db.execute(
        select(AuditLog)
        .where(
            AuditLog.grievance_id == grievance.id,
            AuditLog.action.in_(["routed", "abstained", "canonicalisation_failed"]),
        )
        .order_by(desc(AuditLog.id))
        .limit(1)
    ).scalar_one_or_none()

    return GrievanceDetailResponse(
        id=grievance.id,
        ticket_id=grievance.ticket_id,
        raw_text_redacted=grievance.raw_text_redacted,
        input_mode=grievance.input_mode.value,
        language=grievance.language,
        department_id=grievance.department_id,
        category=grievance.category,
        subcategory=grievance.subcategory,
        district_id=grievance.district_id,
        block_id=grievance.block_id,
        urgency_score=grievance.urgency_score,
        sla_days=grievance.sla_days,
        status=grievance.status.value,
        routing_reason=latest_decision_audit.reason if latest_decision_audit else None,
        processing_stage=stage,
        field_confidences=conf_map,
        created_at=grievance.created_at,
        updated_at=grievance.updated_at,
    )
