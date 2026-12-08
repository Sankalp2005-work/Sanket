"""Live triage preview: what SANKET would decide, and why, before anything is stored.

Runs locally on the offline Sentinel model (no LLM call, nothing persisted), so it is
cheap enough to call on every keystroke and keeps working without network access.
"""

import logging
import time
from dataclasses import dataclass
from typing import Optional

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from app.core.db import get_session_factory
from app.models import Block, District
from app.services.domain_loader import (
    DOMAINS_DIR,
    DomainYamlSchema,
    get_active_domain_runtime,
    get_domain_runtime_by_name,
    parse_and_validate_domain_yaml,
)
from app.services.geo_gazetteer import detect_district, known_districts
from app.services.injection_guard import INJECTION_CONFIDENCE_CAP, scan_for_injection
from app.services.pii_redactor import redact
from app.services.router import compute_overall_confidence
from app.services.sentinel import sentinel_for_domain
from app.services.ticket_id import detect_script_language
from app.services.urgency_model import score_urgency_and_sla

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/triage", tags=["triage"])

_DEFAULT_DOMAIN = "jansunwai_1076"


class TriagePreviewRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=4000)
    domain: Optional[str] = Field(default=None, max_length=64)


class DepartmentScore(BaseModel):
    code: str
    name: str
    probability: float


class EvidenceItem(BaseModel):
    token: str
    weight: float


class DistrictPreview(BaseModel):
    district: Optional[str]
    display_name: Optional[str] = None  # current official name (Faizabad -> Ayodhya)
    confidence: float
    via: str
    block: Optional[str] = None
    candidates: list[str] = Field(default_factory=list)


class UrgencyPreview(BaseModel):
    score: int
    sla_days: int
    signals: list[str]
    safety: list[str] = Field(default_factory=list)


class InjectionPreview(BaseModel):
    suspected: bool
    signals: list[str] = Field(default_factory=list)
    excerpts: list[str] = Field(default_factory=list)


class TriagePreviewResponse(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    domain: str
    redacted_text: str
    pii_counts: dict[str, int]
    language: str
    has_signal: bool
    department: Optional[DepartmentScore]
    ranking: list[DepartmentScore]
    category: Optional[str]
    category_confidence: float
    district: DistrictPreview
    urgency: UrgencyPreview
    evidence: list[EvidenceItem]
    injection: InjectionPreview
    overall_confidence: float
    weakest_field: str
    threshold: float
    decision: str  # "auto_route" | "human_review"
    decision_reason: str
    model_version: str
    latency_ms: float
    context_source: str  # "database" | "config_file"


@dataclass
class _PreviewContext:
    runtime: DomainYamlSchema
    districts: list[str]
    blocks: dict[str, str]
    source: str


def _load_context(domain: Optional[str]) -> _PreviewContext:
    """Active (or named) domain + geography from the DB; config files if the DB is down."""
    try:
        with get_session_factory()() as db:
            runtime = (
                get_domain_runtime_by_name(db, domain) if domain else get_active_domain_runtime(db)
            )
            if runtime is not None:
                districts = [name for (name,) in db.execute(select(District.name)).all()]
                blocks = {
                    block_name: district_name
                    for block_name, district_name in db.execute(
                        select(Block.name, District.name).join(
                            District, Block.district_id == District.id
                        )
                    ).all()
                }
                return _PreviewContext(runtime, districts or known_districts(), blocks, "database")
    except Exception:  # noqa: BLE001 — preview must work without a database
        logger.warning("Triage preview falling back to config files", exc_info=True)

    name = domain or _DEFAULT_DOMAIN
    path = DOMAINS_DIR / f"{name}.yaml"
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Unknown domain '{name}'")
    runtime = parse_and_validate_domain_yaml(path.read_text(encoding="utf-8"))
    return _PreviewContext(runtime, known_districts(), {}, "config_file")


def _sentinel_or_422(runtime: DomainYamlSchema):
    try:
        return sentinel_for_domain(runtime)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


def warm_up() -> None:
    """Train the active domain's Sentinel ahead of the first request."""
    sentinel_for_domain(_load_context(None).runtime)


@router.post("/preview", response_model=TriagePreviewResponse)
def preview_triage(payload: TriagePreviewRequest) -> TriagePreviewResponse:
    """Redact, classify, locate and score a complaint without storing anything."""
    t0 = time.perf_counter()
    ctx = _load_context(payload.domain)
    runtime = ctx.runtime
    model = _sentinel_or_422(runtime)
    dept_cfg = {d.code: d for d in runtime.departments}

    red = redact(payload.text)
    text = red.redacted_text
    pred = model.predict(text, explain=True)
    geo = detect_district(text, ctx.districts, ctx.blocks)

    top_cfg = dept_cfg.get(pred.department or "")
    urgency = score_urgency_and_sla(
        text_redacted=text,
        department_code=pred.department,
        category=pred.category,
        default_sla_days=top_cfg.default_sla_days if top_cfg else 5,
        urgency_prior=top_cfg.default_urgency_prior if top_cfg else None,
    )

    district_conf = geo.confidence if geo.district else 0.0
    injection = scan_for_injection(text)
    gated = {
        "department": pred.department_confidence,
        "category": pred.category_confidence,
        "district": district_conf,
    }
    if injection.suspected:
        gated["department"] = min(gated["department"], INJECTION_CONFIDENCE_CAP)
        gated["category"] = min(gated["category"], INJECTION_CONFIDENCE_CAP)
    overall, weakest, weakest_val = compute_overall_confidence(gated)
    threshold = runtime.abstention_threshold
    if urgency.safety_signals:
        decision = "human_review"
        reason = (
            f"Safety alert ({', '.join(urgency.safety_signals)}): never auto-routed, an officer acts "
            "at once and the citizen is told to call 112."
        )
    elif injection.suspected:
        decision = "human_review"
        reason = (
            "Would go to human review: the text contains instructions addressed to the AI "
            f"({', '.join(injection.signals)}). Sentinel still reads the actual complaint, "
            "but an officer confirms the department."
        )
    elif not pred.informative:
        decision = "human_review"
        reason = "No recognisable civic signal; a human officer would classify this complaint."
    elif overall >= threshold:
        decision = "auto_route"
        reason = (
            f"Would auto-route to {top_cfg.name if top_cfg else pred.department}: every critical "
            f"confidence is at least {threshold:.2f} (weakest: {weakest} {weakest_val:.2f})."
        )
    else:
        decision = "human_review"
        hint = " (no district named)" if weakest == "district" and not geo.district else ""
        reason = (
            f"Would go to human review: {weakest} confidence {weakest_val:.2f} is below "
            f"{threshold:.2f}{hint}. The officer sees these suggestions pre-filled."
        )

    def _score(code: str, prob: float) -> DepartmentScore:
        cfg = dept_cfg.get(code)
        return DepartmentScore(code=code, name=cfg.name if cfg else code, probability=prob)

    return TriagePreviewResponse(
        domain=runtime.domain_name,
        redacted_text=text,
        pii_counts=red.counts_by_type,
        language=detect_script_language(text),
        has_signal=pred.informative,
        department=_score(pred.department, pred.department_confidence) if pred.department else None,
        ranking=[_score(code, prob) for code, prob in pred.ranking],
        category=pred.category,
        category_confidence=pred.category_confidence,
        district=DistrictPreview(**geo.as_dict()),
        urgency=UrgencyPreview(
            score=urgency.urgency_score,
            sla_days=urgency.sla_days,
            signals=urgency.signals_matched,
            safety=urgency.safety_signals,
        ),
        evidence=[EvidenceItem(**e.as_dict()) for e in pred.evidence],
        injection=InjectionPreview(
            suspected=injection.suspected,
            signals=list(injection.signals),
            excerpts=list(injection.excerpts),
        ),
        overall_confidence=round(overall, 4),
        weakest_field=weakest,
        threshold=threshold,
        decision=decision,
        decision_reason=reason,
        model_version=pred.model_version,
        latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        context_source=ctx.source,
    )


@router.get("/model-card")
def sentinel_model_card(domain: Optional[str] = Query(default=None, max_length=64)) -> dict:
    """How the active domain's Sentinel was trained, and how well it cross-validates."""
    ctx = _load_context(domain)
    card = _sentinel_or_422(ctx.runtime).card()
    card["examples_per_department"] = {
        d.code: sum(len(v) for v in d.examples.values()) for d in ctx.runtime.departments
    }
    card["context_source"] = ctx.source
    return card
