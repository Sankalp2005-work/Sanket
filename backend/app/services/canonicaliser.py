import json
import re
import time
from dataclasses import dataclass
from typing import Optional

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_session_factory
from app.core.tracing import estimate_tokens, record_ai_call_trace
from app.models import (
    AuditLog,
    Block,
    Department,
    District,
    Grievance,
    GrievanceFieldConfidence,
    GrievanceStatusEnum,
)
from app.models.grievance_object import GrievanceObject
from app.services.deduplicator import embed_and_deduplicate
from app.services.domain_loader import get_active_domain_runtime
from app.services.llm_client import LLMCallError, LLMClient, get_llm_client
from app.services.router import route_grievance

_JSON_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


@dataclass
class TaxonomyContext:
    domain_name: str
    departments_by_code: dict[str, Department]
    categories_by_code: dict[str, list[str]]
    districts_by_name_lower: dict[str, District]
    districts_by_lgd: dict[str, District]
    blocks_by_name_lower: dict[str, list[Block]]


def load_taxonomy_context(db: Session, domain: Optional[str] = None) -> TaxonomyContext:
    """Load active domain departments, categories, districts, and blocks per-request."""
    active_runtime = get_active_domain_runtime(db)
    resolved_domain = domain or (
        active_runtime.domain_name if active_runtime is not None else "jansunwai_1076"
    )
    depts = (
        db.execute(select(Department).where(Department.domain == resolved_domain))
        .scalars()
        .all()
    )
    districts = db.execute(select(District)).scalars().all()
    blocks = db.execute(select(Block)).scalars().all()

    categories_by_code: dict[str, list[str]] = {}
    if active_runtime is not None and active_runtime.domain_name == resolved_domain:
        for d_cfg in active_runtime.departments:
            categories_by_code[d_cfg.code] = list(d_cfg.categories)

    blocks_by_name: dict[str, list[Block]] = {}
    for blk in blocks:
        blocks_by_name.setdefault(blk.name.strip().lower(), []).append(blk)

    return TaxonomyContext(
        domain_name=resolved_domain,
        departments_by_code={d.code.strip().upper(): d for d in depts},
        categories_by_code=categories_by_code,
        districts_by_name_lower={d.name.strip().lower(): d for d in districts},
        districts_by_lgd={d.lgd_code.strip().upper(): d for d in districts},
        blocks_by_name_lower=blocks_by_name,
    )


def build_canonicalisation_messages(
    redacted_text: str,
    taxonomy: TaxonomyContext,
    evidence_tags: Optional[list[str]] = None,
) -> list[dict[str, str]]:
    """Construct taxonomy-grounded prompt using ONLY post-redaction text."""
    dept_lines = []
    for code, dept in sorted(taxonomy.departments_by_code.items()):
        cats = taxonomy.categories_by_code.get(code, [])
        cats_hint = f" [categories: {', '.join(cats)}]" if cats else ""
        dept_lines.append(f"- {code}: {dept.name}{cats_hint}")
    district_names = sorted(d.name for d in taxonomy.districts_by_name_lower.values())
    block_names = sorted(
        {blk.name for blks in taxonomy.blocks_by_name_lower.values() for blk in blks}
    )

    system_prompt = (
        "You are SANKET's grievance canonicaliser for Uttar Pradesh governance. "
        "Return ONLY valid JSON (no markdown, no prose) matching this exact schema:\n"
        "{\n"
        '  "department": "<exact department code from ALLOWED_DEPARTMENTS>",\n'
        '  "category": "<short category>",\n'
        '  "subcategory": "<optional subcategory or null>",\n'
        '  "district": "<exact district name from ALLOWED_DISTRICTS or null>",\n'
        '  "block": "<exact block name from ALLOWED_BLOCKS or null>",\n'
        '  "summary": "<neutral 1-line summary <= 200 chars, never invent PII>",\n'
        '  "field_confidence": {"department": 0.0-1.0, "category": 0.0-1.0, "district": 0.0-1.0, "block": 0.0-1.0}\n'
        "}\n\n"
        "ALLOWED_DEPARTMENTS:\n"
        + "\n".join(dept_lines)
        + f"\n\nALLOWED_DISTRICTS: {', '.join(district_names)}\n"
        + f"ALLOWED_BLOCKS: {', '.join(block_names)}\n"
        "If district or block is not mentioned in the text, set it to null with low confidence."
    )

    user_content = f"Redacted grievance text:\n{redacted_text}"
    if evidence_tags:
        user_content += f"\n\nCivic photo evidence tags:\n{', '.join(evidence_tags)}"

    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_content},
    ]


def _extract_json_and_validate(
    raw_output: str,
    taxonomy: TaxonomyContext,
) -> tuple[GrievanceObject, Department, Optional[District], Optional[Block]]:
    cleaned = _JSON_FENCE_RE.sub("", raw_output).strip()
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON: {exc}") from exc

    try:
        obj = GrievanceObject.model_validate(parsed)
    except ValidationError as exc:
        raise ValueError(f"Schema validation error: {exc}") from exc

    dept_key = obj.department.strip().upper()
    dept = taxonomy.departments_by_code.get(dept_key)
    if dept is None:
        raise ValueError(
            f"Unknown department '{obj.department}'. Must be one of: {sorted(taxonomy.departments_by_code.keys())}"
        )

    district: Optional[District] = None
    if obj.district is not None and obj.district.strip():
        d_key = obj.district.strip().lower()
        district = taxonomy.districts_by_name_lower.get(
            d_key
        ) or taxonomy.districts_by_lgd.get(obj.district.strip().upper())
        if district is None:
            raise ValueError(
                f"Unknown district '{obj.district}'. Must match seeded UP districts or be null."
            )

    block: Optional[Block] = None
    if obj.block is not None and obj.block.strip():
        candidates = taxonomy.blocks_by_name_lower.get(obj.block.strip().lower(), [])
        if not candidates:
            raise ValueError(
                f"Unknown block '{obj.block}'. Must match seeded UP blocks or be null."
            )
        if district is not None:
            matched = [b for b in candidates if b.district_id == district.id]
            if not matched:
                raise ValueError(
                    f"Block '{obj.block}' does not belong to district '{district.name}'."
                )
            block = matched[0]
        else:
            block = candidates[0]

    return obj, dept, district, block


def canonicalise_grievance(
    grievance_id: int,
    db: Session,
    llm_client: Optional[LLMClient] = None,
    domain: Optional[str] = None,
) -> bool:
    """Canonicalise a redacted grievance via LLM with 1 retry and honest abstention.

    Returns True if canonicalisation succeeded, False if it abstained/failed.
    """
    grievance = db.get(Grievance, grievance_id)
    if grievance is None:
        return False

    client = llm_client or get_llm_client()
    taxonomy = load_taxonomy_context(db, domain=domain)
    grievance.domain = taxonomy.domain_name
    if not taxonomy.departments_by_code:
        grievance.status = GrievanceStatusEnum.abstained
        db.add(
            AuditLog(
                grievance_id=grievance.id,
                action="canonicalisation_failed",
                actor="ai",
                model_version=getattr(client, "model_version", "unknown"),
                reason=f"No departments seeded for domain '{domain}'",
            )
        )
        db.commit()
        return False

    # Hard safety invariant: only post-redaction text (+ civic evidence tags) is ever sent to LLM
    messages = build_canonicalisation_messages(
        grievance.raw_text_redacted,
        taxonomy,
        evidence_tags=grievance.evidence_tags,
    )
    last_error = "Unknown error"

    for attempt in range(2):
        call_type = "canonicalise" if attempt == 0 else "canonicalise_retry"
        prompt_text = json.dumps(messages, ensure_ascii=False)
        t0 = time.perf_counter()
        try:
            raw_response = client.complete(messages)
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            usage = getattr(client, "last_usage", {}) or {}
            in_tok = int(usage.get("input_tokens") or estimate_tokens(prompt_text))
            out_tok = int(usage.get("output_tokens") or estimate_tokens(raw_response))
            record_ai_call_trace(
                call_type=call_type,
                model_version=getattr(client, "model_version", "unknown"),
                grievance_id=grievance.id,
                input_tokens=in_tok,
                output_tokens=out_tok,
                latency_ms=elapsed_ms,
                success=True,
            )
        except LLMCallError as exc:
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            record_ai_call_trace(
                call_type=call_type,
                model_version=getattr(client, "model_version", "unknown"),
                grievance_id=grievance.id,
                input_tokens=estimate_tokens(prompt_text),
                output_tokens=0,
                latency_ms=elapsed_ms,
                success=False,
                error_summary=str(exc),
            )
            grievance.status = GrievanceStatusEnum.abstained
            db.add(
                AuditLog(
                    grievance_id=grievance.id,
                    action="canonicalisation_failed",
                    actor="ai",
                    model_version=getattr(client, "model_version", "unknown"),
                    reason=f"LLM API unavailable: {str(exc)[:300]}",
                )
            )
            db.commit()
            return False

        try:
            obj, dept, district, block = _extract_json_and_validate(raw_response, taxonomy)
            grievance.department_id = dept.id
            grievance.category = obj.category
            grievance.subcategory = obj.subcategory
            grievance.district_id = district.id if district else None
            grievance.block_id = block.id if block else None

            for field_name, conf_val in obj.field_confidence.items():
                db.add(
                    GrievanceFieldConfidence(
                        grievance_id=grievance.id,
                        field_name=field_name,
                        confidence_value=conf_val,
                    )
                )

            # Conservative confidence snapshot: lowest field confidence
            min_conf = min(obj.field_confidence.values())
            loc_note = (
                f"district={district.name}" if district else "district=unspecified"
            )
            db.add(
                AuditLog(
                    grievance_id=grievance.id,
                    action="ai_canonicalised",
                    actor="ai",
                    model_version=getattr(client, "model_version", "unknown"),
                    confidence_at_action=min_conf,
                    reason=f"Classified as {dept.name} / {obj.category} ({loc_note}): {obj.summary}",
                )
            )
            db.commit()
            route_grievance(grievance_id=grievance.id, db=db)
            embed_and_deduplicate(
                grievance_id=grievance.id,
                db=db,
                summary_text=obj.summary,
            )
            return True
        except ValueError as exc:
            last_error = str(exc)
            if attempt == 0:
                messages = [
                    *messages,
                    {"role": "assistant", "content": raw_response},
                    {
                        "role": "user",
                        "content": (
                            f"Your last output was invalid JSON or did not match the schema. "
                            f"Validation error: {last_error}. "
                            "Try again and return ONLY valid JSON matching the schema and allowed taxonomy."
                        ),
                    },
                ]

    grievance.status = GrievanceStatusEnum.abstained
    db.add(
        AuditLog(
            grievance_id=grievance.id,
            action="canonicalisation_failed",
            actor="ai",
            model_version=getattr(client, "model_version", "unknown"),
            reason=f"Abstained after 2 attempts: {last_error[:300]}",
        )
    )
    db.commit()
    return False


def run_canonicalisation_background(grievance_id: int) -> None:
    """Background task wrapper opening an isolated DB session."""
    session_factory = get_session_factory()
    with session_factory() as session:
        canonicalise_grievance(grievance_id=grievance_id, db=session)
