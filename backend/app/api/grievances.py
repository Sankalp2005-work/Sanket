from datetime import date, datetime, time, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import asc, case, desc, func, select
from sqlalchemy.orm import Session, selectinload

from app.core.db import get_db
from app.models import (
    AuditLog,
    Department,
    District,
    DuplicateCluster,
    DuplicateClusterMember,
    Grievance,
    GrievanceStatusEnum,
)
from app.models.schemas import (
    AuditLogEntryResponse,
    DepartmentOption,
    DistrictOption,
    FilterMetaResponse,
    GrievanceDetailResponse,
    GrievanceListItem,
    GrievanceListResponse,
    GrievanceOverrideRequest,
    CitizenVerificationRequest,
)
from app.services.domain_loader import get_active_domain_runtime
from app.services.router import compute_overall_confidence, load_routing_config

router = APIRouter(prefix="/grievances", tags=["grievances"])


def _build_detail_response(grievance: Grievance, db: Session) -> GrievanceDetailResponse:
    conf_map = {
        fc.field_name: fc.confidence_value for fc in grievance.field_confidences
    }
    overall_conf: Optional[float] = None
    if conf_map:
        overall_conf, _, _ = compute_overall_confidence(
            conf_map,
            transcription_confidence=grievance.transcription_confidence,
            tag_confidence=grievance.tag_confidence,
        )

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
            AuditLog.action.in_(["routed", "abstained", "canonicalisation_failed", "overridden"]),
        )
        .order_by(desc(AuditLog.id))
        .limit(1)
    ).scalar_one_or_none()

    cluster_row = db.execute(
        select(DuplicateCluster.id, DuplicateCluster.member_count)
        .join(DuplicateClusterMember, DuplicateClusterMember.cluster_id == DuplicateCluster.id)
        .where(DuplicateClusterMember.grievance_id == grievance.id)
        .limit(1)
    ).first()

    return GrievanceDetailResponse(
        id=grievance.id,
        ticket_id=grievance.ticket_id,
        raw_text_redacted=grievance.raw_text_redacted,
        input_mode=grievance.input_mode.value,
        language=grievance.language,
        domain=grievance.domain,
        department_id=grievance.department_id,
        department_name=grievance.department.name if grievance.department else None,
        department_code=grievance.department.code if grievance.department else None,
        category=grievance.category,
        subcategory=grievance.subcategory,
        district_id=grievance.district_id,
        district_name=grievance.district.name if grievance.district else None,
        block_id=grievance.block_id,
        block_name=grievance.block.name if grievance.block else None,
        urgency_score=grievance.urgency_score,
        sla_days=grievance.sla_days,
        transcription_confidence=grievance.transcription_confidence,
        evidence_tags=grievance.evidence_tags,
        tag_confidence=grievance.tag_confidence,
        status=grievance.status.value,
        overall_confidence=overall_conf,
        cluster_id=cluster_row[0] if cluster_row else None,
        duplicate_count=cluster_row[1] if cluster_row else None,
        routing_reason=latest_decision_audit.reason if latest_decision_audit else None,
        processing_stage=stage,
        field_confidences=conf_map,
        created_at=grievance.created_at,
        updated_at=grievance.updated_at,
    )


@router.get("/meta/filters", response_model=FilterMetaResponse)
def get_filter_metadata(db: Session = Depends(get_db)) -> FilterMetaResponse:
    """Return active-domain departments and seeded districts for officer queue & override UI."""
    runtime_domain = get_active_domain_runtime(db)
    active_domain = (
        runtime_domain.domain_name
        if runtime_domain is not None
        else load_routing_config().domain
    )

    depts = (
        db.execute(
            select(Department)
            .where(Department.domain == active_domain)
            .order_by(asc(Department.name))
        )
        .scalars()
        .all()
    )
    districts = (
        db.execute(select(District).order_by(asc(District.name))).scalars().all()
    )

    return FilterMetaResponse(
        active_domain=active_domain,
        departments=[DepartmentOption.model_validate(d) for d in depts],
        districts=[DistrictOption.model_validate(d) for d in districts],
    )


@router.get("", response_model=GrievanceListResponse)
def list_grievances(
    department_id: Optional[int] = None,
    district_id: Optional[int] = None,
    min_urgency: Optional[int] = Query(default=None, ge=1, le=5),
    max_urgency: Optional[int] = Query(default=None, ge=1, le=5),
    status_filter: Optional[GrievanceStatusEnum] = Query(default=None, alias="status"),
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    abstained_first: bool = True,
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> GrievanceListResponse:
    """List grievances with multi-criteria filters and offset pagination."""
    if min_urgency is not None and max_urgency is not None and min_urgency > max_urgency:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="min_urgency cannot be greater than max_urgency",
        )

    filters = []
    if department_id is not None:
        filters.append(Grievance.department_id == department_id)
    if district_id is not None:
        filters.append(Grievance.district_id == district_id)
    if min_urgency is not None:
        filters.append(Grievance.urgency_score >= min_urgency)
    if max_urgency is not None:
        filters.append(Grievance.urgency_score <= max_urgency)
    if status_filter is not None:
        filters.append(Grievance.status == status_filter)
    if date_from is not None:
        start_dt = datetime.combine(date_from, time.min, tzinfo=timezone.utc)
        filters.append(Grievance.created_at >= start_dt)
    if date_to is not None:
        end_dt = datetime.combine(date_to, time.max, tzinfo=timezone.utc)
        filters.append(Grievance.created_at <= end_dt)

    total = db.execute(
        select(func.count(Grievance.id)).where(*filters)
    ).scalar_one()

    order_clauses = []
    if abstained_first:
        order_clauses.append(
            case((Grievance.status == GrievanceStatusEnum.abstained, 0), else_=1)
        )
    order_clauses.extend(
        [
            desc(func.coalesce(Grievance.urgency_score, 0)),
            desc(Grievance.created_at),
            desc(Grievance.id),
        ]
    )

    rows = (
        db.execute(
            select(Grievance)
            .options(
                selectinload(Grievance.field_confidences),
                selectinload(Grievance.department),
                selectinload(Grievance.district),
            )
            .where(*filters)
            .order_by(*order_clauses)
            .limit(limit)
            .offset(offset)
        )
        .scalars()
        .all()
    )

    row_ids = [r.id for r in rows]
    cluster_map: dict[int, tuple[int, int]] = {}
    if row_ids:
        cluster_rows = db.execute(
            select(
                DuplicateClusterMember.grievance_id,
                DuplicateCluster.id,
                DuplicateCluster.member_count,
            )
            .join(DuplicateCluster, DuplicateCluster.id == DuplicateClusterMember.cluster_id)
            .where(DuplicateClusterMember.grievance_id.in_(row_ids))
        ).all()
        for gid, cid, mcount in cluster_rows:
            cluster_map[gid] = (cid, mcount)

    items: list[GrievanceListItem] = []
    for row in rows:
        conf_map = {fc.field_name: fc.confidence_value for fc in row.field_confidences}
        overall_conf: Optional[float] = None
        if conf_map:
            overall_conf, _, _ = compute_overall_confidence(
                conf_map,
                transcription_confidence=row.transcription_confidence,
                tag_confidence=row.tag_confidence,
            )
        snippet_text = row.raw_text_redacted.strip()
        if len(snippet_text) > 160:
            snippet_text = f"{snippet_text[:157]}..."
        cluster_info = cluster_map.get(row.id)
        items.append(
            GrievanceListItem(
                id=row.id,
                ticket_id=row.ticket_id,
                snippet=snippet_text,
                input_mode=row.input_mode.value,
                language=row.language,
                domain=row.domain,
                department_id=row.department_id,
                department_name=row.department.name if row.department else None,
                department_code=row.department.code if row.department else None,
                district_id=row.district_id,
                district_name=row.district.name if row.district else None,
                category=row.category,
                urgency_score=row.urgency_score,
                sla_days=row.sla_days,
                overall_confidence=overall_conf,
                cluster_id=cluster_info[0] if cluster_info else None,
                duplicate_count=cluster_info[1] if cluster_info else None,
                status=row.status.value,
                created_at=row.created_at,
            )
        )

    return GrievanceListResponse(items=items, total=total, limit=limit, offset=offset)


@router.get("/by-ticket/{ticket_id}", response_model=GrievanceDetailResponse)
def get_grievance_by_ticket(
    ticket_id: str,
    db: Session = Depends(get_db),
) -> GrievanceDetailResponse:
    """Retrieve a stored grievance by its public ticket_id (case-insensitive)."""
    cleaned = ticket_id.strip()
    if not cleaned:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Ticket ID cannot be empty.",
        )
    grievance = db.execute(
        select(Grievance).where(func.lower(Grievance.ticket_id) == cleaned.lower())
    ).scalar_one_or_none()
    if grievance is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ticket '{cleaned}' not found",
        )
    return _build_detail_response(grievance, db)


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
    return _build_detail_response(grievance, db)


@router.patch("/{grievance_id}/override", response_model=GrievanceDetailResponse)
def override_grievance(
    grievance_id: int,
    payload: GrievanceOverrideRequest,
    db: Session = Depends(get_db),
) -> GrievanceDetailResponse:
    """Human officer override of department (and optional district) with mandatory audit reason."""
    grievance = db.get(Grievance, grievance_id)
    if grievance is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Grievance {grievance_id} not found",
        )

    new_dept = db.get(Department, payload.new_department_id)
    if new_dept is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Department {payload.new_department_id} not found",
        )

    new_district_note = ""
    if payload.new_district_id is not None:
        new_dist = db.get(District, payload.new_district_id)
        if new_dist is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"District {payload.new_district_id} not found",
            )
        if grievance.district_id != new_dist.id:
            grievance.block_id = None
        grievance.district_id = new_dist.id
        new_district_note = f", district='{new_dist.name}'"

    prev_dept_name = grievance.department.name if grievance.department else "Unassigned"
    grievance.department_id = new_dept.id
    grievance.status = GrievanceStatusEnum.overridden

    actor = (payload.officer_id or "").strip() or "officer_1076_mvp"
    db.add(
        AuditLog(
            grievance_id=grievance.id,
            action="overridden",
            actor=actor,
            model_version=None,
            confidence_at_action=None,
            reason=(
                f"Override: {prev_dept_name} -> {new_dept.name}{new_district_note} | "
                f"Reason: {payload.reason}"
            ),
        )
    )
    db.commit()
    db.refresh(grievance)
    return _build_detail_response(grievance, db)


@router.get("/{grievance_id}/audit", response_model=list[AuditLogEntryResponse])
def get_grievance_audit_history(
    grievance_id: int,
    db: Session = Depends(get_db),
) -> list[AuditLogEntryResponse]:
    """Return full chronological append-only audit trail for a grievance."""
    grievance = db.get(Grievance, grievance_id)
    if grievance is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Grievance {grievance_id} not found",
        )

    entries = (
        db.execute(
            select(AuditLog)
            .where(AuditLog.grievance_id == grievance_id)
            .order_by(asc(AuditLog.id))
        )
        .scalars()
        .all()
    )
    return [AuditLogEntryResponse.model_validate(entry) for entry in entries]


@router.post("/{grievance_id}/verify", response_model=GrievanceDetailResponse)
def verify_grievance_resolution(
    grievance_id: int,
    payload: CitizenVerificationRequest,
    db: Session = Depends(get_db),
) -> GrievanceDetailResponse:
    """Citizen resolution verification: close on yes/partially or reopen on no."""
    grievance = db.get(Grievance, grievance_id)
    if grievance is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Grievance {grievance_id} not found",
        )

    note_suffix = f" | Note: {payload.note.strip()}" if payload.note and payload.note.strip() else ""
    if payload.choice in {"yes", "partially"}:
        grievance.status = GrievanceStatusEnum.closed
        action = "citizen_verified_closed"
        reason = f"Citizen verified resolution ({payload.choice}); ticket closed.{note_suffix}"
    else:
        grievance.status = GrievanceStatusEnum.pending
        action = "citizen_reopened"
        reason = f"Citizen flagged work unsatisfactory (no); ticket reopened for re-inspection.{note_suffix}"

    db.add(
        AuditLog(
            grievance_id=grievance.id,
            action=action,
            actor="citizen_tracker",
            model_version=None,
            confidence_at_action=None,
            reason=reason,
        )
    )
    db.commit()
    db.refresh(grievance)
    return _build_detail_response(grievance, db)
