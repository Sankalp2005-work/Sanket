import json
import re
from dataclasses import dataclass
from typing import Optional

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_session_factory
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
from app.services.llm_client import LLMCallError, LLMClient, get_llm_client
from app.services.router import route_grievance

_JSON_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


@dataclass
class TaxonomyContext:
    departments_by_code: dict[str, Department]
    districts_by_name_lower: dict[str, District]
    districts_by_lgd: dict[str, District]
    blocks_by_name_lower: dict[str, list[Block]]


def load_taxonomy_context(db: Session, domain: str = "jansunwai_1076") -> TaxonomyContext:
    """Load seeded departments, districts, and blocks for strict taxonomy grounding."""
    depts = db.execute(select(Department).where(Department.domain == domain)).scalars().all()
    districts = db.execute(select(District)).scalars().all()
    blocks = db.execute(select(Block)).scalars().all()

    blocks_by_name: dict[str, list[Block]] = {}
    for blk in blocks:
        blocks_by_name.setdefault(blk.name.strip().lower(), []).append(blk)

    return TaxonomyContext(
        departments_by_code={d.code.strip().upper(): d for d in depts},
        districts_by_name_lower={d.name.strip().lower(): d for d in districts},
        districts_by_lgd={d.lgd_code.strip().upper(): d for d in districts},
        blocks_by_name_lower=blocks_by_name,
    )


def build_canonicalisation_messages(
    redacted_text: str,
    taxonomy: TaxonomyContext,
) -> list[dict[str, str]]:
    """Construct taxonomy-grounded prompt using ONLY post-redaction text."""
    dept_lines = [
        f"- {code}: {dept.name}"
        for code, dept in sorted(taxonomy.departments_by_code.items())
    ]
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

    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": f"Redacted grievance text:\n{redacted_text}"},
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
    domain: str = "jansunwai_1076",
) -> bool:
    """Canonicalise a redacted grievance via LLM with 1 retry and honest abstention.

    Returns True if canonicalisation succeeded, False if it abstained/failed.
    """
    grievance = db.get(Grievance, grievance_id)
    if grievance is None:
        return False

    client = llm_client or get_llm_client()
    taxonomy = load_taxonomy_context(db, domain=domain)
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

    # Hard safety invariant: only post-redaction text is ever sent to LLM
    messages = build_canonicalisation_messages(grievance.raw_text_redacted, taxonomy)
    last_error = "Unknown error"

    for attempt in range(2):
        try:
            raw_response = client.complete(messages)
        except LLMCallError as exc:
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
