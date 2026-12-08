from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import yaml
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import Department, DomainConfig

DOMAINS_DIR = Path(__file__).resolve().parents[3] / "config" / "domains"


class DomainDepartmentSchema(BaseModel):
    code: str = Field(..., min_length=2, max_length=64)
    name: str = Field(..., min_length=2, max_length=200)
    default_sla_days: int = Field(default=5, ge=1, le=90)
    default_urgency_prior: int = Field(default=1, ge=1, le=5)
    categories: list[str] = Field(default_factory=list, min_length=1)
    # Optional training examples for the offline Sentinel model, keyed by category.
    examples: dict[str, list[str]] = Field(default_factory=dict)

    @field_validator("code")
    @classmethod
    def normalize_code(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if not cleaned or " " in cleaned:
            raise ValueError("Department code must be non-empty without spaces")
        return cleaned

    @model_validator(mode="after")
    def check_example_categories(self) -> "DomainDepartmentSchema":
        unknown = sorted(set(self.examples) - set(self.categories))
        if unknown:
            raise ValueError(
                f"Department {self.code}: examples reference unknown categories {unknown}"
            )
        cleaned: dict[str, list[str]] = {}
        for cat, texts in self.examples.items():
            kept = [t.strip() for t in (texts or []) if isinstance(t, str) and t.strip()]
            if any(len(t) > 500 for t in kept):
                raise ValueError(f"Department {self.code}: examples must be <= 500 characters")
            cleaned[cat] = kept
        self.examples = cleaned
        return self


class DomainSpikeSchema(BaseModel):
    window_hours: int = Field(default=48, ge=1)
    min_count: int = Field(default=10, ge=2)


class DomainYamlSchema(BaseModel):
    domain_name: str = Field(..., min_length=2, max_length=64)
    display_name: str = Field(..., min_length=2, max_length=200)
    taxonomy_version: str = Field(default="1.0", min_length=1, max_length=32)
    abstention_threshold: float = Field(..., ge=0.0, le=1.0)
    confidence_aggregation: str = Field(default="min_dept_category_district")
    # Require the offline Sentinel to corroborate the LLM before auto-routing.
    dual_key_verification: bool = True
    jurisdiction_notes: Optional[str] = None
    spike_detection: DomainSpikeSchema = Field(default_factory=DomainSpikeSchema)
    departments: list[DomainDepartmentSchema] = Field(..., min_length=1)

    @field_validator("departments")
    @classmethod
    def check_unique_dept_codes(
        cls, value: list[DomainDepartmentSchema]
    ) -> list[DomainDepartmentSchema]:
        codes = [d.code for d in value]
        if len(codes) != len(set(codes)):
            raise ValueError("Duplicate department codes in domain YAML")
        return value


def parse_and_validate_domain_yaml(yaml_content: str) -> DomainYamlSchema:
    """Strictly parse and validate a domain YAML string; raises ValueError on invalid input."""
    if not yaml_content or not yaml_content.strip():
        raise ValueError("YAML content cannot be empty")
    try:
        raw = yaml.safe_load(yaml_content)
    except yaml.YAMLError as exc:
        raise ValueError(f"Invalid YAML syntax: {exc}") from exc
    if not isinstance(raw, dict):
        raise ValueError("Domain YAML root must be a mapping/object")
    return DomainYamlSchema.model_validate(raw)


def sync_domain_departments(db: Session, parsed: DomainYamlSchema) -> None:
    """Upsert departments for the parsed domain without removing other domains' departments."""
    for dept_cfg in parsed.departments:
        existing = db.execute(
            select(Department).where(
                Department.domain == parsed.domain_name,
                Department.code == dept_cfg.code,
            )
        ).scalar_one_or_none()
        if existing is None:
            db.add(
                Department(
                    name=dept_cfg.name,
                    code=dept_cfg.code,
                    domain=parsed.domain_name,
                    taxonomy_version=parsed.taxonomy_version,
                )
            )
        else:
            existing.name = dept_cfg.name
            existing.taxonomy_version = parsed.taxonomy_version
    db.flush()


def seed_default_domain_configs(db: Session) -> list[DomainConfig]:
    """Idempotently load /config/domains/*.yaml into domain_configs."""
    if not DOMAINS_DIR.exists():
        return []

    has_any_active = (
        db.execute(select(DomainConfig).where(DomainConfig.is_active.is_(True)))
        .scalars()
        .first()
        is not None
    )

    loaded: list[DomainConfig] = []
    for yaml_path in sorted(DOMAINS_DIR.glob("*.yaml")):
        raw_text = yaml_path.read_text(encoding="utf-8")
        parsed = parse_and_validate_domain_yaml(raw_text)
        sync_domain_departments(db, parsed)

        row = db.execute(
            select(DomainConfig).where(DomainConfig.domain_name == parsed.domain_name)
        ).scalar_one_or_none()
        if row is None:
            activate_now = (not has_any_active) and parsed.domain_name == "jansunwai_1076"
            row = DomainConfig(
                domain_name=parsed.domain_name,
                display_name=parsed.display_name,
                yaml_content=raw_text,
                is_active=activate_now,
                activated_at=datetime.now(timezone.utc) if activate_now else None,
            )
            db.add(row)
            if activate_now:
                has_any_active = True
        loaded.append(row)

    db.commit()
    return loaded


def activate_domain_config(config_id: int, db: Session) -> DomainConfig:
    """Re-validate YAML and atomically switch active domain in a single transaction."""
    target = db.get(DomainConfig, config_id)
    if target is None:
        raise KeyError(f"Domain config {config_id} not found")

    parsed = parse_and_validate_domain_yaml(target.yaml_content)
    sync_domain_departments(db, parsed)

    now_ts = datetime.now(timezone.utc)
    db.execute(update(DomainConfig).values(is_active=False))
    target.is_active = True
    target.activated_at = now_ts
    db.commit()
    db.refresh(target)
    return target


def get_active_domain_runtime(db: Session) -> Optional[DomainYamlSchema]:
    """Load and parse the currently active DomainConfig fresh per-request (no stale cache)."""
    active = (
        db.execute(select(DomainConfig).where(DomainConfig.is_active.is_(True)))
        .scalars()
        .first()
    )
    if active is None:
        # Ensure defaults are seeded if DB is fresh
        seed_default_domain_configs(db)
        active = (
            db.execute(select(DomainConfig).where(DomainConfig.is_active.is_(True)))
            .scalars()
            .first()
        )
    if active is None:
        return None
    return parse_and_validate_domain_yaml(active.yaml_content)


def get_domain_runtime_by_name(db: Session, domain_name: str) -> Optional[DomainYamlSchema]:
    """Parse a domain adapter by name: stored config first, then config/domains/<name>.yaml."""
    row = db.execute(
        select(DomainConfig).where(DomainConfig.domain_name == domain_name)
    ).scalar_one_or_none()
    if row is not None:
        return parse_and_validate_domain_yaml(row.yaml_content)
    path = DOMAINS_DIR / f"{domain_name}.yaml"
    if path.exists():
        parsed = parse_and_validate_domain_yaml(path.read_text(encoding="utf-8"))
        if parsed.domain_name == domain_name:
            return parsed
    return None
