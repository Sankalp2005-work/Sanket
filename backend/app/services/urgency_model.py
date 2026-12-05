from typing import Optional
from pydantic import BaseModel, Field


class UrgencyPrediction(BaseModel):
    urgency_score: int = Field(..., ge=1, le=5)
    sla_days: int = Field(..., ge=1)
    scoring_path: str
    signals_matched: list[str] = Field(default_factory=list)


_CRITICAL_KEYWORDS = [
    "live wire",
    "bijli ka taar",
    "electrocut",
    "sparking",
    "short circuit",
    "fire",
    "aag",
    "collapse",
    "dengue",
    "epidemic",
    "emergency",
    "करंट",
    "तार टूट",
    "डेंगू",
    "आग",
    "आपात",
    "गिर गया",
]

_HIGH_KEYWORDS = [
    "no water",
    "paani nahi",
    "ganda paani",
    "handpump",
    "3 mahine",
    "months",
    "transformer",
    "outage",
    "batti gul",
    "waterlogging",
    "जलभराव",
    "पानी नहीं",
    "गंदा पानी",
    "हैंडपंप",
    "महीने",
    "ट्रांसफार्मर",
    "बिजली नहीं",
]

_MEDIUM_KEYWORDS = [
    "broken road",
    "sadak",
    "gaddha",
    "pothole",
    "drain",
    "naali",
    "school",
    "teacher",
    "anganwadi",
    "सड़क",
    "गड्ढा",
    "नाली",
    "स्कूल",
    "आंगनवाड़ी",
]

_ROUTINE_KEYWORDS = [
    "certificate",
    "mutation",
    "record",
    "ration",
    "streetlight",
    "दस्तावेज",
    "प्रमाणपत्र",
    "स्ट्रीटलाइट",
]


def score_urgency_and_sla(
    text_redacted: str,
    department_code: Optional[str] = None,
    category: Optional[str] = None,
    default_sla_days: int = 5,
    urgency_prior: Optional[int] = None,
) -> UrgencyPrediction:
    """Rule-based urgency (1-5) and SLA-day estimator with explicit signal tracking."""
    haystack = f"{text_redacted} {category or ''}".lower()

    matched_critical = [kw for kw in _CRITICAL_KEYWORDS if kw in haystack]
    if matched_critical:
        return UrgencyPrediction(
            urgency_score=5,
            sla_days=1,
            scoring_path="rule_based_v1",
            signals_matched=matched_critical[:5],
        )

    matched_high = [kw for kw in _HIGH_KEYWORDS if kw in haystack]
    if matched_high:
        return UrgencyPrediction(
            urgency_score=4,
            sla_days=min(default_sla_days, 2),
            scoring_path="rule_based_v1",
            signals_matched=matched_high[:5],
        )

    matched_medium = [kw for kw in _MEDIUM_KEYWORDS if kw in haystack]
    if matched_medium:
        return UrgencyPrediction(
            urgency_score=3,
            sla_days=min(default_sla_days, 5),
            scoring_path="rule_based_v1",
            signals_matched=matched_medium[:5],
        )

    matched_routine = [kw for kw in _ROUTINE_KEYWORDS if kw in haystack]
    if matched_routine:
        return UrgencyPrediction(
            urgency_score=2,
            sla_days=max(default_sla_days, 5),
            scoring_path="rule_based_v1",
            signals_matched=matched_routine[:5],
        )

    # Config-driven department urgency prior if no text keywords matched
    effective_prior = urgency_prior if urgency_prior is not None else (
        3 if department_code in {"UPPCL_POWER", "HEALTH_CMO"} else 1
    )
    if effective_prior >= 3:
        return UrgencyPrediction(
            urgency_score=min(5, effective_prior),
            sla_days=min(default_sla_days, 2),
            scoring_path="rule_based_v1",
            signals_matched=[f"dept_prior:{department_code or 'config'}"],
        )

    return UrgencyPrediction(
        urgency_score=max(1, min(5, effective_prior)),
        sla_days=max(default_sla_days, 7) if effective_prior == 1 else default_sla_days,
        scoring_path="rule_based_v1",
        signals_matched=["default_low"],
    )
