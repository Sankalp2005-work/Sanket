"""Closing the loop: officer resolution, Resolution Integrity Check, citizen confirmation.

Officer side (``/grievances/{id}/...``):
- ``POST resolution-check``  dry run: grade a draft reply while the officer types.
- ``POST resolve``            record the reply; a flagged reply needs ``acknowledge_flags``.
- ``GET  resolutions``        history of replies and citizen verdicts.

Citizen side (``/track/{ticket_id}``), public and PII-free:
- ``GET``           status, department, SLA, plain-language timeline (English + Hindi).
- ``POST feedback`` satisfied -> closed; not satisfied -> reopened and back to the department.

``GET /analytics/resolution-quality`` summarises disposal quality per department.
"""

import logging
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Literal, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.access import officer_actor
from app.core.config import get_settings
from app.core.db import get_db
from app.models import AuditLog, Department, Grievance, GrievanceResolution, GrievanceStatusEnum
from app.services import loop_watchdog, messaging, otp, resolution_call
from app.services.domain_loader import get_domain_runtime_by_name
from app.services.geo_gazetteer import display_name
from app.services.phone_code import phone_code
from app.services.pii_redactor import redact
from app.services.resolution_integrity import RIC_VERSION, IntegrityReport, assess_resolution
from app.services.sentinel import sentinel_for_domain
from app.services.text_norm import normalise_text

logger = logging.getLogger(__name__)

router = APIRouter(tags=["resolution"])

PRIOR_NOTES_WINDOW = 300
RESOLVABLE = {
    GrievanceStatusEnum.auto_routed,
    GrievanceStatusEnum.overridden,
    GrievanceStatusEnum.reopened,
}
FEEDBACK_REASONS = {
    "not_resolved": ("Problem not solved", "समस्या हल नहीं हुई"),
    "partially_resolved": ("Only partly solved", "आंशिक समाधान"),
    "no_site_visit": ("No one visited the site", "मौके पर कोई नहीं आया"),
    "wrong_department": ("Wrong department", "गलत विभाग"),
    "other": ("Other", "अन्य"),
}


# ----------------------------------------------------------------------------- schemas
class IntegrityFlagOut(BaseModel):
    code: str
    severity: str
    message: str


class IntegrityReportOut(BaseModel):
    score: int
    verdict: str
    flags: list[IntegrityFlagOut]
    strengths: list[str]
    similar_replies: int
    note_department: Optional[str]
    version: str


class ResolutionCheckRequest(BaseModel):
    note: str = Field(..., min_length=1, max_length=2000)


class ResolutionCheckResponse(BaseModel):
    redacted_note: str
    pii_counts: dict[str, int]
    report: IntegrityReportOut


class ResolveRequest(BaseModel):
    note: str = Field(..., min_length=1, max_length=2000)
    officer_id: Optional[str] = Field(default=None, max_length=120)
    acknowledge_flags: bool = False


class ResolutionOut(BaseModel):
    id: int
    officer_id: str
    note_redacted: str
    integrity_score: int
    integrity_verdict: str
    integrity_flags: list[IntegrityFlagOut]
    flags_acknowledged: bool
    citizen_satisfied: Optional[bool]
    feedback_reason: Optional[str]
    feedback_comment_redacted: Optional[str]
    feedback_at: Optional[datetime]
    created_at: datetime


class ResolveResponse(BaseModel):
    grievance_id: int
    status: str
    resolution: ResolutionOut


class TimelineEvent(BaseModel):
    event: str
    at: datetime
    label_en: str
    label_hi: str


class TrackResponse(BaseModel):
    ticket_id: str
    status: str
    stage_en: str
    stage_hi: str
    department_name: Optional[str]
    district_name: Optional[str]
    category: Optional[str]
    filed_at: datetime
    sla_days: Optional[int]
    sla_due_at: Optional[datetime]
    days_open: int
    overdue: bool
    timeline: list[TimelineEvent]
    latest_reply: Optional[str]
    latest_reply_at: Optional[datetime]
    feedback_allowed: bool
    feedback_reasons: dict[str, list[str]]
    feedback: Optional[dict]
    phone_code: Optional[str] = None
    escalation_level: int = 0  # 0 = with the department (L1); 1..3 = L2..L4
    verification_required: bool = False


class FeedbackRequest(BaseModel):
    satisfied: bool
    reason: Optional[Literal["not_resolved", "partially_resolved", "no_site_visit", "wrong_department", "other"]] = None
    comment: Optional[str] = Field(default=None, max_length=500)


class DepartmentQuality(BaseModel):
    department_code: str
    department_name: str
    resolutions: int
    flagged: int
    flagged_rate: float
    copy_paste: int
    reopened: int
    confirmed: int
    avg_score: float


class RepeatedReply(BaseModel):
    note: str
    count: int


class ResolutionQualityResponse(BaseModel):
    total_resolutions: int
    flagged: int
    flagged_rate: float
    copy_paste: int
    awaiting_citizen: int
    citizen_confirmed: int
    citizen_reopened: int
    reopen_rate: Optional[float]
    avg_score: Optional[float]
    by_department: list[DepartmentQuality]
    most_repeated_replies: list[RepeatedReply]
    checker_version: str


# ----------------------------------------------------------------------------- helpers
def _get_grievance(db: Session, grievance_id: int) -> Grievance:
    grievance = db.get(Grievance, grievance_id)
    if grievance is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Grievance {grievance_id} not found")
    return grievance


def _assess(db: Session, grievance: Grievance, note_redacted: str) -> IntegrityReport:
    prior = [
        n
        for (n,) in db.execute(
            select(GrievanceResolution.note_redacted)
            .where(GrievanceResolution.grievance_id != grievance.id)
            .order_by(desc(GrievanceResolution.id))
            .limit(PRIOR_NOTES_WINDOW)
        ).all()
    ]
    sentinel, names = None, {}
    try:
        runtime = get_domain_runtime_by_name(db, grievance.domain)
        if runtime is not None:
            sentinel = sentinel_for_domain(runtime)
            names = {d.code: d.name for d in runtime.departments}
    except Exception:  # noqa: BLE001 — the topic check is optional; the rest still runs
        logger.warning("Resolution check without Sentinel for %s", grievance.ticket_id, exc_info=True)
    return assess_resolution(
        note_redacted,
        grievance.raw_text_redacted,
        grievance.department.code if grievance.department else None,
        sentinel,
        prior,
        names,
    )


def _report_out(report: IntegrityReport) -> IntegrityReportOut:
    return IntegrityReportOut(**report.as_dict())


def _resolution_out(r: GrievanceResolution) -> ResolutionOut:
    return ResolutionOut(
        id=r.id,
        officer_id=r.officer_id,
        note_redacted=r.note_redacted,
        integrity_score=r.integrity_score,
        integrity_verdict=r.integrity_verdict,
        integrity_flags=[IntegrityFlagOut(**f) for f in (r.integrity_flags or [])],
        flags_acknowledged=r.flags_acknowledged,
        citizen_satisfied=r.citizen_satisfied,
        feedback_reason=r.feedback_reason,
        feedback_comment_redacted=r.feedback_comment_redacted,
        feedback_at=r.feedback_at,
        created_at=r.created_at,
    )


# ----------------------------------------------------------------------------- officer side
@router.post("/grievances/{grievance_id}/resolution-check", response_model=ResolutionCheckResponse)
def check_resolution(
    grievance_id: int, payload: ResolutionCheckRequest, db: Session = Depends(get_db)
) -> ResolutionCheckResponse:
    """Grade a draft reply without saving it (live feedback while the officer types)."""
    grievance = _get_grievance(db, grievance_id)
    red = redact(payload.note)
    report = _assess(db, grievance, red.redacted_text)
    return ResolutionCheckResponse(
        redacted_note=red.redacted_text, pii_counts=red.counts_by_type, report=_report_out(report)
    )


@router.post("/grievances/{grievance_id}/resolve", response_model=ResolveResponse)
def resolve_grievance(
    grievance_id: int, payload: ResolveRequest, request: Request, db: Session = Depends(get_db)
) -> ResolveResponse:
    """Record an officer's resolution. The ticket waits for the citizen to confirm it."""
    grievance = _get_grievance(db, grievance_id)
    if grievance.department_id is None or grievance.status not in RESOLVABLE:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Grievance is '{grievance.status.value}'. Only tickets assigned to a department "
            "(auto-routed, confirmed by an officer, or reopened) can be resolved.",
        )
    red = redact(payload.note)
    report = _assess(db, grievance, red.redacted_text)
    if report.verdict != "specific" and not payload.acknowledge_flags:
        raise HTTPException(
            422,
            {
                "message": "The reply was flagged. Improve it, or resubmit with acknowledge_flags=true.",
                "report": report.as_dict(),
            },
        )

    actor = officer_actor(request, payload.officer_id)
    resolution = GrievanceResolution(
        grievance_id=grievance.id,
        officer_id=actor,
        note_redacted=red.redacted_text,
        integrity_score=report.score,
        integrity_verdict=report.verdict,
        integrity_flags=[f.as_dict() for f in report.flags],
        integrity_version=report.version,
        flags_acknowledged=bool(report.flags) and payload.acknowledge_flags,
    )
    db.add(resolution)
    grievance.status = GrievanceStatusEnum.resolved
    flag_note = ""
    if report.flags:
        codes = ", ".join(f.code for f in report.flags)
        flag_note = f"; flags: {codes}" + (" (acknowledged by officer)" if payload.acknowledge_flags else "")
    db.add(
        AuditLog(
            grievance_id=grievance.id,
            action="resolved",
            actor=actor,
            model_version=report.version,
            confidence_at_action=round(report.score / 100.0, 2),
            reason=(
                f"Resolution reported, integrity {report.score}/100 ({report.verdict}{flag_note}). "
                f"Awaiting citizen confirmation. Reply: {red.redacted_text[:300]}"
            ),
        )
    )
    db.commit()
    db.refresh(resolution)
    messaging.notify_status(grievance.id, "resolved")
    # Ring the citizen right away and ask, by keypad or voice, whether it is really fixed.
    resolution_call.start(grievance.id)
    return ResolveResponse(
        grievance_id=grievance.id, status=grievance.status.value, resolution=_resolution_out(resolution)
    )


@router.get("/grievances/{grievance_id}/resolutions", response_model=list[ResolutionOut])
def list_resolutions(grievance_id: int, db: Session = Depends(get_db)) -> list[ResolutionOut]:
    _get_grievance(db, grievance_id)
    rows = db.execute(
        select(GrievanceResolution)
        .where(GrievanceResolution.grievance_id == grievance_id)
        .order_by(GrievanceResolution.id)
    ).scalars()
    return [_resolution_out(r) for r in rows]


# ----------------------------------------------------------------------------- citizen side
_STAGES = {
    GrievanceStatusEnum.pending: ("Received", "प्राप्त हुई"),
    GrievanceStatusEnum.auto_routed: ("With the department", "विभाग के पास"),
    GrievanceStatusEnum.abstained: ("Under officer review", "अधिकारी समीक्षा में"),
    GrievanceStatusEnum.overridden: ("With the department", "विभाग के पास"),
    GrievanceStatusEnum.resolved: ("Awaiting your confirmation", "आपकी पुष्टि की प्रतीक्षा"),
    GrievanceStatusEnum.reopened: ("Reopened, back with the department", "पुनः खोली गई, विभाग के पास"),
    GrievanceStatusEnum.closed: ("Closed", "बंद"),
}
_TIMELINE = {
    "created": ("Complaint received", "शिकायत दर्ज हुई"),
    "routed": ("Sent to the department", "विभाग को भेजी गई"),
    "abstained": ("Sent to an officer for review", "अधिकारी समीक्षा के लिए भेजी गई"),
    "overridden": ("Department confirmed by an officer", "अधिकारी ने विभाग तय किया"),
    "resolved": ("Department reported it resolved", "विभाग ने समाधान की सूचना दी"),
    "reopened": ("Reopened on your feedback", "आपकी प्रतिक्रिया पर पुनः खोली गई"),
    "closed": ("Closed after your confirmation", "आपकी पुष्टि के बाद बंद"),
    "safety_alert": ("Marked urgent for your safety: an officer acts now. In danger? Call 112.",
                     "आपकी सुरक्षा के लिए तुरंत अधिकारी को भेजी गई। खतरा हो तो 112 पर कॉल करें।"),
    "citizen_added_detail": ("You added details for the officer via Sahayak", "सहायक के ज़रिए आपने अधिकारी के लिए जानकारी जोड़ी"),
    "escalated": ("Deadline passed: escalated to a senior officer", "समय-सीमा निकलने पर वरिष्ठ अधिकारी को भेजी गई"),
    "citizen_reminder": ("We asked you again: is it fixed?", "आपसे फिर पूछा गया: क्या समस्या हल हुई?"),
    "citizen_callback_needed": ("A helpline agent will call you to confirm", "हेल्पलाइन से आपको पुष्टि के लिए कॉल आएगी"),
    "filing_call_verified": ("Mobile verified using the call keypad", "कॉल के दौरान कीपैड से मोबाइल सत्यापित हुआ"),
}


def _get_by_ticket(db: Session, ticket_id: str) -> Grievance:
    grievance = db.execute(
        select(Grievance).where(Grievance.ticket_id == ticket_id.strip().upper())
    ).scalar_one_or_none()
    if grievance is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No complaint with this ticket number")
    return grievance


def _track(db: Session, grievance: Grievance) -> TrackResponse:
    events = db.execute(
        select(AuditLog.action, AuditLog.created_at)
        .where(AuditLog.grievance_id == grievance.id, AuditLog.action.in_(list(_TIMELINE)))
        .order_by(AuditLog.id)
    ).all()
    latest = db.execute(
        select(GrievanceResolution)
        .where(GrievanceResolution.grievance_id == grievance.id)
        .order_by(desc(GrievanceResolution.id))
        .limit(1)
    ).scalar_one_or_none()

    now = datetime.now(timezone.utc)
    filed = grievance.created_at
    if filed.tzinfo is None:
        filed = filed.replace(tzinfo=timezone.utc)
    due = filed + timedelta(days=grievance.sla_days) if grievance.sla_days else None
    open_states = grievance.status not in {GrievanceStatusEnum.closed, GrievanceStatusEnum.resolved}
    stage_en, stage_hi = _STAGES.get(grievance.status, (grievance.status.value, grievance.status.value))
    feedback = None
    if latest is not None and latest.citizen_satisfied is not None:
        feedback = {
            "satisfied": latest.citizen_satisfied,
            "reason": latest.feedback_reason,
            "at": latest.feedback_at.isoformat() if latest.feedback_at else None,
        }
    return TrackResponse(
        ticket_id=grievance.ticket_id,
        status=grievance.status.value,
        stage_en=stage_en,
        stage_hi=stage_hi,
        department_name=grievance.department.name if grievance.department else None,
        district_name=display_name(grievance.district.name) if grievance.district else None,
        category=grievance.category,
        filed_at=filed,
        sla_days=grievance.sla_days,
        sla_due_at=due,
        days_open=max(0, (now - filed).days),
        overdue=bool(due and open_states and now > due),
        timeline=[
            TimelineEvent(event=a, at=t, label_en=_TIMELINE[a][0], label_hi=_TIMELINE[a][1])
            for a, t in events
        ],
        latest_reply=latest.note_redacted if latest else None,
        latest_reply_at=latest.created_at if latest else None,
        feedback_allowed=grievance.status == GrievanceStatusEnum.resolved and latest is not None,
        feedback_reasons={k: list(v) for k, v in FEEDBACK_REASONS.items()},
        feedback=feedback,
        phone_code=phone_code(grievance.ticket_id),
        verification_required=get_settings().citizen_otp_required,
        escalation_level=loop_watchdog.escalation_level(db, grievance.id),
    )


def _close_on_citizen_confirmation(grievance: Grievance) -> None:
    """The only code path in SANKET that closes a complaint.

    SANKET never closes a complaint on its own: not the AI, not a timer, not an officer's
    "resolved". Only the citizen's explicit confirmation does, and only for a ticket the
    department has reported resolved. ``tests/test_responsible_ai_validation.py`` fails if
    a closing assignment appears anywhere else, or if this is called from anywhere but
    the citizen-feedback endpoint.
    """
    if grievance.status != GrievanceStatusEnum.resolved:
        raise ValueError("Only a ticket awaiting citizen confirmation can be closed")
    grievance.status = GrievanceStatusEnum.closed


@router.get("/track/{ticket_id}", response_model=TrackResponse)
def track(ticket_id: str, db: Session = Depends(get_db)) -> TrackResponse:
    """Public status page data. Contains no complaint text and no personal data."""
    return _track(db, _get_by_ticket(db, ticket_id))


def require_citizen(grievance: Grievance, token: Optional[str]) -> None:
    """With CITIZEN_OTP_REQUIRED, citizen actions need the token from a WhatsApp code."""
    if get_settings().citizen_otp_required and not otp.check_token(token, grievance.id):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Verify your mobile number with the one-time code sent on WhatsApp first.",
        )


def apply_citizen_feedback(
    db: Session,
    grievance: Grievance,
    satisfied: bool,
    reason: Optional[str],
    comment: Optional[str],
    channel: str,
    notify: bool = True,
) -> Grievance:
    """The citizen's verdict on a reported fix, from the web page or from WhatsApp.

    Satisfied -> closed (the only closing path); not satisfied -> reopened. Commits.
    """
    latest = db.execute(
        select(GrievanceResolution)
        .where(GrievanceResolution.grievance_id == grievance.id)
        .order_by(desc(GrievanceResolution.id))
        .limit(1)
    ).scalar_one_or_none()
    if grievance.status != GrievanceStatusEnum.resolved or latest is None:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Feedback opens once the department reports the problem resolved."
        )
    if not satisfied and reason is None:
        raise HTTPException(422, "Tell us why it is not resolved.")

    comment = redact(comment).redacted_text if comment else None
    latest.citizen_satisfied = satisfied
    latest.feedback_reason = None if satisfied else reason
    latest.feedback_comment_redacted = comment
    latest.feedback_at = datetime.now(timezone.utc)
    via = "" if channel == "web" else f" (via {channel})"
    if satisfied:
        _close_on_citizen_confirmation(grievance)
        action, text = "closed", f"Citizen confirmed the problem is resolved{via}."
    else:
        grievance.status = GrievanceStatusEnum.reopened
        label = FEEDBACK_REASONS[reason or "other"][0]
        action = "reopened"
        text = f"Citizen says not resolved{via}: {label}." + (f" Comment: {comment}" if comment else "")
    db.add(AuditLog(grievance_id=grievance.id, action=action, actor="citizen", reason=text))
    db.commit()
    db.refresh(grievance)
    if notify:
        messaging.notify_status(grievance.id, action)
    if action == "reopened":
        # A second "not fixed" goes straight to a senior officer.
        loop_watchdog.on_reopen(db, grievance, notify=notify)
    return grievance


@router.post("/track/{ticket_id}/feedback", response_model=TrackResponse)
def citizen_feedback(
    ticket_id: str,
    payload: FeedbackRequest,
    db: Session = Depends(get_db),
    x_citizen_token: Optional[str] = Header(default=None),
) -> TrackResponse:
    """Citizen confirms the fix (ticket closes) or says it is not fixed (ticket reopens)."""
    grievance = _get_by_ticket(db, ticket_id)
    require_citizen(grievance, x_citizen_token)
    grievance = apply_citizen_feedback(
        db, grievance, payload.satisfied, payload.reason, payload.comment, channel="web"
    )
    return _track(db, grievance)


# ----------------------------------------------------------------------------- analytics
@router.get("/analytics/resolution-quality", response_model=ResolutionQualityResponse)
def resolution_quality(db: Session = Depends(get_db)) -> ResolutionQualityResponse:
    """Disposal quality: how many replies are specific, copy-pasted, confirmed or reopened."""
    rows = db.execute(
        select(GrievanceResolution, Department.code, Department.name)
        .join(Grievance, Grievance.id == GrievanceResolution.grievance_id)
        .join(Department, Department.id == Grievance.department_id, isouter=True)
    ).all()
    per: dict[str, dict] = {}
    notes = Counter()
    for res, code, name in rows:
        key = code or "UNASSIGNED"
        d = per.setdefault(
            key,
            {"name": name or "Unassigned", "n": 0, "flagged": 0, "copy": 0, "reopened": 0, "confirmed": 0, "score": 0},
        )
        d["n"] += 1
        d["score"] += res.integrity_score
        codes = {f.get("code") for f in (res.integrity_flags or [])}
        if res.integrity_verdict != "specific":
            d["flagged"] += 1
        if "copy_paste" in codes:
            d["copy"] += 1
        if res.citizen_satisfied is True:
            d["confirmed"] += 1
        elif res.citizen_satisfied is False:
            d["reopened"] += 1
        notes[" ".join(normalise_text(res.note_redacted).split())] += 1

    total = sum(d["n"] for d in per.values())
    flagged = sum(d["flagged"] for d in per.values())
    confirmed = sum(d["confirmed"] for d in per.values())
    reopened = sum(d["reopened"] for d in per.values())
    answered = confirmed + reopened
    return ResolutionQualityResponse(
        total_resolutions=total,
        flagged=flagged,
        flagged_rate=round(flagged / total, 4) if total else 0.0,
        copy_paste=sum(d["copy"] for d in per.values()),
        awaiting_citizen=total - answered,
        citizen_confirmed=confirmed,
        citizen_reopened=reopened,
        reopen_rate=round(reopened / answered, 4) if answered else None,
        avg_score=round(sum(d["score"] for d in per.values()) / total, 1) if total else None,
        by_department=sorted(
            (
                DepartmentQuality(
                    department_code=code,
                    department_name=d["name"],
                    resolutions=d["n"],
                    flagged=d["flagged"],
                    flagged_rate=round(d["flagged"] / d["n"], 4),
                    copy_paste=d["copy"],
                    reopened=d["reopened"],
                    confirmed=d["confirmed"],
                    avg_score=round(d["score"] / d["n"], 1),
                )
                for code, d in per.items()
            ),
            key=lambda q: -q.flagged_rate,
        ),
        most_repeated_replies=[
            RepeatedReply(note=n, count=c) for n, c in notes.most_common(5) if c > 1
        ],
        checker_version=RIC_VERSION,
    )
