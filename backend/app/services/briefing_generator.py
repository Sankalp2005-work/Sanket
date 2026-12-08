import hashlib
import json
import re
import time
from datetime import datetime, timezone
from typing import Any, Optional

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.tracing import estimate_tokens, record_ai_call_trace
from app.models import Department
from app.services.analytics_service import (
    get_category_trends,
    get_department_backlog,
    get_district_heatmap,
)
from app.services.json_reply import parse_json_reply
from app.services.llm_client import LLMCallError, LLMClient, get_llm_client
from app.services.spike_detector import detect_spikes

_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
_NUMBER_RE = re.compile(r"\b\d+(?:\.\d+)?\b")


class BriefingResponse(BaseModel):
    briefing_hi: str
    generated_at: datetime
    generation_mode: str  # "llm" | "template_fallback"
    validation_notes: Optional[str] = None
    source_facts: dict[str, Any]


def collect_briefing_source_facts(db: Session, days: int = 7) -> dict[str, Any]:
    """Pull aggregated facts directly from Phase 10 analytics services."""
    heatmap = get_district_heatmap(db)
    trends = get_category_trends(db, days=days, limit=5)
    backlog = get_department_backlog(db)
    spikes = detect_spikes(db)

    total_complaints = sum(d.total_count for d in heatmap.districts)
    total_auto_routed = sum(d.auto_routed_count for d in heatmap.districts)
    total_abstained = sum(d.abstained_count for d in heatmap.districts)
    total_overridden = sum(d.overridden_count for d in heatmap.districts)
    total_open_backlog = sum(b.open_total for b in backlog)

    return {
        "window_days": days,
        "total_complaints": total_complaints,
        "total_open_backlog": total_open_backlog,
        "auto_routed_count": total_auto_routed,
        "abstained_count": total_abstained,
        "overridden_count": total_overridden,
        "districts": [
            {
                "name": d.district_name,
                "total": d.total_count,
                "high_urgency": d.high_urgency_count,
            }
            for d in heatmap.districts
            if d.total_count > 0
        ],
        "top_categories": [
            {"category": t.category, "count": t.count, "share_pct": t.share_pct}
            for t in trends
        ],
        "department_backlog": [
            {
                "department": b.department_name,
                "code": b.department_code,
                "open_total": b.open_total,
                "abstained": b.abstained_count,
            }
            for b in backlog
        ],
        "active_spikes": [
            {
                "district": s.district_name,
                "category": s.category,
                "count": s.complaint_count,
                "window_hours": s.window_hours,
            }
            for s in spikes
        ],
    }


def render_template_briefing_hi(facts: dict[str, Any]) -> str:
    """Deterministic Hindi daily briefing built strictly from `facts`."""
    total = facts["total_complaints"]
    auto_r = facts["auto_routed_count"]
    abstained = facts["abstained_count"]
    open_b = facts["total_open_backlog"]

    lines = [
        f"आज की दैनिक समीक्षा: कुल {total} शिकायतें दर्ज हुई हैं, जिनमें से {auto_r} स्वतः भेजी गईं और {abstained} मानव समीक्षा हेतु रोकी गईं।",
    ]

    if facts["department_backlog"]:
        top_dept = facts["department_backlog"][0]
        lines.append(
            f"सर्वाधिक लंबित मामले {top_dept['department']} ({top_dept['open_total']} लंबित) में हैं; कुल खुला बैकलॉग {open_b} है।"
        )

    if facts["top_categories"]:
        cats_str = ", ".join(
            f"{c['category']} ({c['count']})" for c in facts["top_categories"][:3]
        )
        lines.append(f"प्रमुख श्रेणियां: {cats_str}।")

    if facts["districts"]:
        top_dist = facts["districts"][0]
        lines.append(
            f"जिला स्तर पर सर्वाधिक {top_dist['total']} शिकायतें {top_dist['name']} जिले से प्राप्त हुईं।"
        )

    if facts["active_spikes"]:
        sp = facts["active_spikes"][0]
        lines.append(
            f"स्पाइक चेतावनी: {sp['district']} में {sp['category']} की {sp['count']} शिकायतें पिछले {sp['window_hours']} घंटों में दर्ज हुई हैं — त्वरित कार्रवाई अपेक्षित है।"
        )
    else:
        lines.append("पिछले 48 घंटों में किसी जिले या श्रेणी में असामान्य स्पाइक दर्ज नहीं हुआ है।")

    return "\n".join(lines[:5])


def _extract_allowed_numbers(facts: dict[str, Any]) -> set[str]:
    nums: set[str] = set()
    for m in _NUMBER_RE.findall(json.dumps(facts, ensure_ascii=False)):
        nums.add(m)
        if "." in m:
            nums.add(m.split(".")[0])
    # Allow small structural numbers like "5", "48", "1076"
    nums.update({"48", "1076"})
    return nums


def _validate_briefing_output(
    text: str,
    facts: dict[str, Any],
    all_known_departments: list[str],
) -> Optional[str]:
    cleaned = text.strip()
    if not cleaned:
        return "Empty briefing text"
    if len(cleaned) > 1600:
        return "Briefing exceeded max 1600 characters"
    if not _DEVANAGARI_RE.search(cleaned):
        return "Briefing does not contain Devanagari Hindi script"

    # Reject hallucinated numbers not present in source facts
    allowed_nums = _extract_allowed_numbers(facts)
    found_nums = _NUMBER_RE.findall(cleaned)
    unknown_nums = [n for n in found_nums if n not in allowed_nums]
    if unknown_nums:
        return f"Hallucinated numbers not in source facts: {unknown_nums}"

    # Reject any known department name whose open_total is 0 and isn't in active spikes
    active_dept_names = {
        b["department"].lower()
        for b in facts["department_backlog"]
        if b["open_total"] > 0
    }
    for dept_name in all_known_departments:
        if dept_name.lower() not in active_dept_names and dept_name.lower() in cleaned.lower():
            return f"Mentioned department '{dept_name}' which has 0 open complaints in source facts"

    return None


BRIEFING_CACHE_SECONDS = 15 * 60
_BRIEFING_CACHE: dict[str, tuple[float, "BriefingResponse"]] = {}


def generate_hindi_briefing(
    db: Session,
    llm_client: Optional[LLMClient] = None,
    days: int = 7,
) -> BriefingResponse:
    """Generate a ~5-line Hindi daily briefing strictly grounded in Phase 10 facts."""
    facts = collect_briefing_source_facts(db, days=days)
    all_depts = [
        d.name for d in db.execute(select(Department)).scalars().all()
    ]
    # The same facts give the same briefing: reuse a validated LLM briefing instead of paying
    # (and waiting) again on every page load. New complaints change the facts and the key.
    cache_key = hashlib.sha256(json.dumps(facts, ensure_ascii=False, sort_keys=True, default=str).encode()).hexdigest()
    cached = _BRIEFING_CACHE.get(cache_key) if llm_client is None else None
    if cached and cached[0] > time.monotonic():
        return cached[1]
    # A dashboard is waiting: on a rate limit, use the verified template rather than waiting.
    client = llm_client or get_llm_client(rate_limit_retries=0)

    system_prompt = (
        "You are SANKET's administrative briefing writer for Uttar Pradesh department heads. "
        "Write a concise 4-5 line daily summary in clear Devanagari Hindi (दैनिक समीक्षा) using ONLY "
        "the exact numbers, department names, district names, and spikes provided in the JSON facts. "
        "Do NOT invent any new number, district, or department. Return ONLY JSON: "
        '{"briefing_hi": "<4-5 lines of Hindi text>"}.'
    )
    messages = [
        {"role": "system", "content": system_prompt},
        {
            "role": "user",
            "content": f"Verified aggregated facts:\n{json.dumps(facts, ensure_ascii=False)}",
        },
    ]

    last_issue: Optional[str] = None
    for attempt in range(2):
        prompt_str = json.dumps(messages, ensure_ascii=False)
        t0 = time.perf_counter()
        try:
            raw = client.complete(messages)
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            usage = getattr(client, "last_usage", {}) or {}
            record_ai_call_trace(
                call_type="briefing",
                model_version=getattr(client, "model_version", "unknown"),
                input_tokens=int(usage.get("input_tokens") or estimate_tokens(prompt_str)),
                output_tokens=int(usage.get("output_tokens") or estimate_tokens(raw)),
                latency_ms=elapsed_ms,
                success=True,
            )
            parsed = parse_json_reply(raw)
            candidate_text = str(parsed.get("briefing_hi", "")).strip()
        except (LLMCallError, Exception) as exc:
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            record_ai_call_trace(
                call_type="briefing",
                model_version=getattr(client, "model_version", "unknown"),
                input_tokens=estimate_tokens(prompt_str),
                output_tokens=0,
                latency_ms=elapsed_ms,
                success=False,
                error_summary=str(exc),
            )
            last_issue = f"LLM unavailable or invalid JSON: {exc}"
            break

        validation_err = _validate_briefing_output(candidate_text, facts, all_depts)
        if validation_err is None:
            result = BriefingResponse(
                briefing_hi=candidate_text,
                generated_at=datetime.now(timezone.utc),
                generation_mode="llm",
                validation_notes=None,
                source_facts=facts,
            )
            if llm_client is None:
                _BRIEFING_CACHE.clear()  # keep only the latest facts
                _BRIEFING_CACHE[cache_key] = (time.monotonic() + BRIEFING_CACHE_SECONDS, result)
            return result

        last_issue = validation_err
        if attempt == 0:
            messages = [
                *messages,
                {"role": "assistant", "content": raw},
                {
                    "role": "user",
                    "content": (
                        f"Validation failed: {validation_err}. "
                        "Rewrite using ONLY exact numbers and active departments from the JSON facts."
                    ),
                },
            ]

    fallback_text = render_template_briefing_hi(facts)
    return BriefingResponse(
        briefing_hi=fallback_text,
        generated_at=datetime.now(timezone.utc),
        generation_mode="template_fallback",
        validation_notes=last_issue,
        source_facts=facts,
    )
