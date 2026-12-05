from pathlib import Path
from typing import Optional
import yaml
from pydantic import BaseModel, Field

from sqlalchemy.orm import Session

from app.models import (
    AuditLog,
    Department,
    District,
    Grievance,
    GrievanceStatusEnum,
)
from app.services.urgency_model import score_urgency_and_sla

DEFAULT_ROUTING_CONFIG_PATH = (
    Path(__file__).resolve().parents[2] / "config" / "routing_config.yaml"
)


class RoutingConfig(BaseModel):
    domain: str = "jansunwai_1076"
    confidence_aggregation: str = "min_dept_category_district"
    abstention_threshold: float = Field(..., ge=0.0, le=1.0)
    urgency_model_mode: str = "rule_based"
    department_sla_days: dict[str, int] = Field(default_factory=dict)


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
) -> tuple[float, str, float]:
    """Compute overall confidence as min(department, category, district).

    Justification: Misrouting either department or district costs 15+ extra days,
    so overall routing certainty is bounded by the weakest critical routing field.
    """
    critical_fields = ("department", "category", "district")
    present = {k: float(field_confidences[k]) for k in critical_fields if k in field_confidences}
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

    config = load_routing_config(config_path)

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

    urgency_pred = score_urgency_and_sla(
        text_redacted=grievance.raw_text_redacted,
        department_code=dept_code,
        category=grievance.category,
        default_sla_days=default_sla,
    )
    grievance.urgency_score = urgency_pred.urgency_score
    grievance.sla_days = urgency_pred.sla_days

    conf_map = {
        fc.field_name: fc.confidence_value for fc in grievance.field_confidences
    }
    overall_conf, weakest_field, weakest_val = compute_overall_confidence(conf_map)

    if dept is None:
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
