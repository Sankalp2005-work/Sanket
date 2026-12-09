from pathlib import Path
from typing import Optional
import yaml
from pydantic import BaseModel, Field

from sqlalchemy import inspect, select
from sqlalchemy.orm import Session

from app.models import (
    AuditLog,
    Department,
    District,
    Grievance,
    GrievanceStatusEnum,
)
from app.services.domain_loader import get_active_domain_runtime
from app.services.urgency_model import SAFETY_ADVICE_EN, score_urgency_and_sla

DEFAULT_ROUTING_CONFIG_PATH = (
    Path(__file__).resolve().parents[2] / "config" / "routing_config.yaml"
)


class RoutingConfig(BaseModel):
    domain: str = "jansunwai_1076"
    confidence_aggregation: str = "min_dept_category_district"
    abstention_threshold: float = Field(..., ge=0.0, le=1.0)
    urgency_model_mode: str = "rule_based"
    department_sla_days: dict[str, int] = Field(default_factory=dict)


TRIAGE_STARTED = "triage_started_status"  # db.info key: {grievance_id: status when triage began}


def superseded(db: Session, grievance: Grievance) -> bool:
    """True if someone else (an officer) changed the ticket's status while the AI was working.

    Background triage of a new complaint can take seconds (LLM call). If an officer overrides,
    resolves or closes it meanwhile, the AI's late answer must not overwrite that action.
    """
    loaded = db.info.get(TRIAGE_STARTED, {}).get(grievance.id)
    if loaded is None:
        history = inspect(grievance).attrs.status.history
        loaded = (list(history.unchanged) or list(history.deleted) or [None])[0]
    with db.no_autoflush:
        current = db.execute(select(Grievance.status).where(Grievance.id == grievance.id)).scalar_one_or_none()
    return loaded is not None and current is not None and current != loaded


def discard_superseded(db: Session, grievance_id: int, model_version: str) -> None:
    db.rollback()
    db.add(AuditLog(
        grievance_id=grievance_id, action="triage_superseded", actor="ai", model_version=model_version,
        reason="An officer acted on this complaint while the AI was still triaging it; "
               "the AI's late result was discarded and the officer's action stands.",
    ))
    db.commit()


class RoutingResult(BaseModel):
    grievance_id: int
    status: str
    overall_confidence: float
    weakest_field: str
    urgency_score: int
    sla_days: int
    reason: str


def load_routing_config(config_path: Optional[Path] = None) -> RoutingConfig:
    """Load routing threshold and SLA priors from YAML config (never hardcoded)."""
    path = config_path or DEFAULT_ROUTING_CONFIG_PATH
    with path.open("r", encoding="utf-8") as fh:
        raw = yaml.safe_load(fh)
    return RoutingConfig.model_validate(raw)


def compute_overall_confidence(
    field_confidences: dict[str, float],
    transcription_confidence: Optional[float] = None,
    tag_confidence: Optional[float] = None,
) -> tuple[float, str, float]:
    """Compute overall confidence as min(department, category, district, modality_confidence).

    Justification: Misrouting either department or district costs 15+ extra days,
    and garbled audio / ambiguous photo tags must degrade overall certainty toward abstention.
    """
    critical_fields = ("department", "category", "district")
    present = {k: float(field_confidences[k]) for k in critical_fields if k in field_confidences}
    if transcription_confidence is not None:
        present["transcription"] = float(transcription_confidence)
    if tag_confidence is not None:
        present["vision_tags"] = float(tag_confidence)
    if not present:
        return 0.0, "department", 0.0
    weakest_field = min(present, key=lambda k: present[k])
    weakest_val = present[weakest_field]
    return weakest_val, weakest_field, weakest_val


def route_grievance(
    grievance_id: int,
    db: Session,
    config_path: Optional[Path] = None,
    model_version: str = "router-v1",
) -> RoutingResult:
    """Score urgency/SLA and either auto-route or abstain based on config threshold."""
    grievance = db.get(Grievance, grievance_id)
    if grievance is None:
        raise ValueError(f"Grievance {grievance_id} not found")

    if config_path is not None:
        config = load_routing_config(config_path)
        urgency_priors: dict[str, int] = {}
        active_domain_label = config.domain
    else:
        runtime_domain = get_active_domain_runtime(db)
        if runtime_domain is not None:
            config = RoutingConfig(
                domain=runtime_domain.domain_name,
                confidence_aggregation=runtime_domain.confidence_aggregation,
                abstention_threshold=runtime_domain.abstention_threshold,
                department_sla_days={
                    d.code: d.default_sla_days for d in runtime_domain.departments
                },
            )
            urgency_priors = {
                d.code: d.default_urgency_prior for d in runtime_domain.departments
            }
            active_domain_label = runtime_domain.domain_name
        else:
            config = load_routing_config(None)
            urgency_priors = {}
            active_domain_label = config.domain

    dept: Optional[Department] = (
        db.get(Department, grievance.department_id)
        if grievance.department_id is not None
        else None
    )
    district: Optional[District] = (
        db.get(District, grievance.district_id)
        if grievance.district_id is not None
        else None
    )

    dept_code = dept.code if dept else None
    default_sla = config.department_sla_days.get(dept_code or "", 5)
    dept_prior = urgency_priors.get(dept_code or "")

    urgency_pred = score_urgency_and_sla(
        text_redacted=grievance.raw_text_redacted,
        department_code=dept_code,
        category=grievance.category,
        default_sla_days=default_sla,
        urgency_prior=dept_prior,
    )
    grievance.urgency_score = urgency_pred.urgency_score
    grievance.sla_days = urgency_pred.sla_days

    conf_map = {
        fc.field_name: fc.effective_value for fc in grievance.field_confidences
    }
    overall_conf, weakest_field, weakest_val = compute_overall_confidence(
        conf_map,
        transcription_confidence=grievance.transcription_confidence,
        tag_confidence=grievance.tag_confidence,
    )

    if superseded(db, grievance):
        discard_superseded(db, grievance.id, model_version)
        db.refresh(grievance)
        return RoutingResult(
            grievance_id=grievance.id, status=grievance.status.value, overall_confidence=overall_conf,
            weakest_field=weakest_field, urgency_score=grievance.urgency_score or urgency_pred.urgency_score,
            sla_days=grievance.sla_days or urgency_pred.sla_days, reason="Officer acted first; AI result discarded.",
        )

    if urgency_pred.safety_signals:
        # A threat to someone's safety is never routed by the AI alone, however confident.
        grievance.status = GrievanceStatusEnum.abstained
        reason = (
            f"Safety alert ({', '.join(urgency_pred.safety_signals)}): never auto-routed; an officer "
            f"must act now{f' (AI suggestion: {dept.name})' if dept else ''}. {SAFETY_ADVICE_EN} "
            f"[urgency=5/5, SLA=1d, {urgency_pred.scoring_path}]."
        )
        audit_action = "abstained"
        db.add(
            AuditLog(
                grievance_id=grievance.id,
                action="safety_alert",
                actor="ai",
                model_version=urgency_pred.scoring_path,
                confidence_at_action=overall_conf,
                reason=f"Safety words in the complaint: {', '.join(urgency_pred.safety_signals)}. "
                       "Held for immediate officer action; the citizen was shown the 112 emergency number.",
            )
        )
    elif dept is None:
        grievance.status = GrievanceStatusEnum.abstained
        reason = (
            f"Abstained — department could not be resolved from canonicaliser; "
            f"sent to human review queue [urgency={urgency_pred.urgency_score}/5, "
            f"SLA={urgency_pred.sla_days}d, {urgency_pred.scoring_path}]."
        )
        audit_action = "abstained"
    elif overall_conf < config.abstention_threshold:
        grievance.status = GrievanceStatusEnum.abstained
        reason = (
            f"Abstained — {weakest_field} confidence ({weakest_val:.2f}) is below "
            f"threshold {config.abstention_threshold:.2f}; routed to human review queue "
            f"[urgency={urgency_pred.urgency_score}/5, SLA={urgency_pred.sla_days}d, "
            f"{urgency_pred.scoring_path}]."
        )
        audit_action = "abstained"
    else:
        grievance.status = GrievanceStatusEnum.auto_routed
        loc_label = f"{district.name} district" if district else "district-unassigned"
        reason = (
            f"Routed to {dept.name} ({loc_label}) — category '{grievance.category}' "
            f"and {weakest_field} ({overall_conf:.2f}) meet threshold "
            f"{config.abstention_threshold:.2f} [urgency={urgency_pred.urgency_score}/5, "
            f"SLA={urgency_pred.sla_days}d, {urgency_pred.scoring_path}]."
        )
        audit_action = "routed"

    db.add(
        AuditLog(
            grievance_id=grievance.id,
            action=audit_action,
            actor="ai",
            model_version=model_version,
            confidence_at_action=overall_conf,
            reason=reason,
        )
    )
    db.commit()
    db.refresh(grievance)

    return RoutingResult(
        grievance_id=grievance.id,
        status=grievance.status.value,
        overall_confidence=overall_conf,
        weakest_field=weakest_field,
        urgency_score=urgency_pred.urgency_score,
        sla_days=urgency_pred.sla_days,
        reason=reason,
    )
