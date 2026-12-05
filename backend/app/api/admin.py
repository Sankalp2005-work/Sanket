from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import asc, select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models import DomainConfig
from app.services.domain_loader import (
    DomainDepartmentSchema,
    activate_domain_config,
    parse_and_validate_domain_yaml,
    seed_default_domain_configs,
)

router = APIRouter(prefix="/admin/domain-configs", tags=["admin"])


class DomainConfigSummary(BaseModel):
    id: int
    domain_name: str
    display_name: str
    is_active: bool
    activated_at: Optional[datetime] = None
    created_at: datetime
    abstention_threshold: float
    departments: list[DomainDepartmentSchema]
    yaml_content: str


class DomainConfigCreateRequest(BaseModel):
    yaml_content: str = Field(..., min_length=10)


def _to_summary(row: DomainConfig) -> DomainConfigSummary:
    parsed = parse_and_validate_domain_yaml(row.yaml_content)
    return DomainConfigSummary(
        id=row.id,
        domain_name=row.domain_name,
        display_name=row.display_name,
        is_active=row.is_active,
        activated_at=row.activated_at,
        created_at=row.created_at,
        abstention_threshold=parsed.abstention_threshold,
        departments=parsed.departments,
        yaml_content=row.yaml_content,
    )


@router.get("", response_model=list[DomainConfigSummary])
def list_domain_configs(db: Session = Depends(get_db)) -> list[DomainConfigSummary]:
    """List all validated domain configs and show which is currently active."""
    rows = db.execute(select(DomainConfig).order_by(asc(DomainConfig.id))).scalars().all()
    if not rows:
        seed_default_domain_configs(db)
        rows = db.execute(select(DomainConfig).order_by(asc(DomainConfig.id))).scalars().all()
    return [_to_summary(r) for r in rows]


@router.post("", response_model=DomainConfigSummary, status_code=status.HTTP_201_CREATED)
def create_domain_config(
    payload: DomainConfigCreateRequest,
    db: Session = Depends(get_db),
) -> DomainConfigSummary:
    """Validate and store a new domain YAML config as inactive."""
    try:
        parsed = parse_and_validate_domain_yaml(payload.yaml_content)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid domain YAML configuration: {exc}",
        ) from exc

    existing = db.execute(
        select(DomainConfig).where(DomainConfig.domain_name == parsed.domain_name)
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Domain '{parsed.domain_name}' already exists.",
        )

    row = DomainConfig(
        domain_name=parsed.domain_name,
        display_name=parsed.display_name,
        yaml_content=payload.yaml_content,
        is_active=False,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _to_summary(row)


@router.post("/{config_id}/activate", response_model=DomainConfigSummary)
def activate_domain_endpoint(
    config_id: int,
    db: Session = Depends(get_db),
) -> DomainConfigSummary:
    """Re-validate and atomically activate the chosen domain without restart."""
    try:
        activated = activate_domain_config(config_id, db)
    except KeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Domain activation aborted — invalid YAML: {exc}",
        ) from exc
    return _to_summary(activated)
