from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

import yaml
from pydantic import BaseModel, Field
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.models import Department, District, Grievance

DEFAULT_CONFIG_PATH = (
    Path(__file__).resolve().parents[2] / "config" / "routing_config.yaml"
)


class SpikeThresholdConfig(BaseModel):
    window_hours: int = Field(48, ge=1)
    min_count: int = Field(10, ge=2)


class SpikeAlertItem(BaseModel):
    district_id: int
    district_name: str
    department_id: Optional[int] = None
    department_name: Optional[str] = None
    category: str
    complaint_count: int
    window_hours: int
    threshold: int
    alert_message: str


def load_spike_config(config_path: Optional[Path] = None) -> SpikeThresholdConfig:
    path = config_path or DEFAULT_CONFIG_PATH
    with path.open("r", encoding="utf-8") as fh:
        raw = yaml.safe_load(fh) or {}
    spike_raw = raw.get("spike_detection") or {}
    return SpikeThresholdConfig.model_validate(spike_raw)


def detect_spikes(
    db: Session,
    window_hours: Optional[int] = None,
    min_count: Optional[int] = None,
    config_path: Optional[Path] = None,
) -> list[SpikeAlertItem]:
    """Compute district + category complaint spikes exceeding configurable threshold."""
    cfg = load_spike_config(config_path)
    effective_hours = window_hours if window_hours is not None else cfg.window_hours
    effective_min = min_count if min_count is not None else cfg.min_count

    cutoff = datetime.now(timezone.utc) - timedelta(hours=effective_hours)

    stmt = (
        select(
            District.id.label("district_id"),
            District.name.label("district_name"),
            Department.id.label("department_id"),
            Department.name.label("department_name"),
            Grievance.category.label("category"),
            func.count(Grievance.id).label("complaint_count"),
        )
        .join(District, District.id == Grievance.district_id)
        .outerjoin(Department, Department.id == Grievance.department_id)
        .where(
            Grievance.created_at >= cutoff,
            Grievance.district_id.is_not(None),
        )
        .group_by(
            District.id,
            District.name,
            Department.id,
            Department.name,
            Grievance.category,
        )
        .having(func.count(Grievance.id) >= effective_min)
        .order_by(desc(func.count(Grievance.id)))
    )

    rows = db.execute(stmt).all()
    alerts: list[SpikeAlertItem] = []
    for row in rows:
        cat_label = row.category or "Uncategorised"
        alerts.append(
            SpikeAlertItem(
                district_id=row.district_id,
                district_name=row.district_name,
                department_id=row.department_id,
                department_name=row.department_name,
                category=cat_label,
                complaint_count=int(row.complaint_count),
                window_hours=effective_hours,
                threshold=effective_min,
                alert_message=(
                    f"{row.district_name} — {cat_label}: {int(row.complaint_count)} "
                    f"complaints in {effective_hours} hours (threshold {effective_min})"
                ),
            )
        )
    return alerts
