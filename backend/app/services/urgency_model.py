"""Rule-based urgency (1-5) and SLA, with every matched signal listed.

Keywords match whole words only (``aag`` = fire does not match ``aage`` = ahead); a
trailing ``*`` marks a stem that may take suffixes (``electrocut*`` -> electrocuted).
The complaint text is read first; the category name is only a fallback signal.

**Safety signals** (violence, threats, harassment, floods, people trapped, deaths, snake
bites, drowning) are a separate list: they score 5 and the router never auto-routes such
a complaint. A person must look at it at once, and the citizen is told to call 112.
"""

import re
from functools import lru_cache
from typing import Optional

from pydantic import BaseModel, Field

from app.services.text_norm import bounded_pattern, normalise_text


class UrgencyPrediction(BaseModel):
    urgency_score: int = Field(..., ge=1, le=5)
    sla_days: int = Field(..., ge=1)
    scoring_path: str
    signals_matched: list[str] = Field(default_factory=list)
    # Non-empty: a threat to someone's safety. Never auto-routed; the citizen sees 112.
    safety_signals: list[str] = Field(default_factory=list)


SCORING_PATH = "rule_based_v2"

SAFETY_ADVICE_HI = "आपकी जान या सुरक्षा को खतरा हो तो तुरंत 112 पर कॉल करें। यह शिकायत तुरंत एक अधिकारी देखेंगे।"
SAFETY_ADVICE_EN = "If anyone is in danger, call 112 now. An officer will look at this complaint immediately."

_SAFETY_KEYWORDS = [
    # violence and threats
    "maar peet", "maar-peet", "maarpeet", "marpeet", "peet diya", "peet diye", "peet raha", "peet rahe", "pitai",
    "dhamki", "dhamkiya*", "jaan se maar*", "maar dal*", "maar daal*", "hatya", "murder*", "qatl", "katl",
    "goli maar*", "goli chal*", "firing", "assault*", "attack*", "hamla", "ghayal", "acid", "tezaab", "tejab",
    "kidnap*", "apharan", "agwa", "suicide", "aatmahatya", "atmahatya",
    "मारपीट", "मार-पीट", "पीटा", "पीटी", "पिटाई", "धमकी", "जान से मार*", "हत्या", "गोली मार*", "गोली चल*", "हमला",
    "घायल", "तेजाब", "अपहरण", "आत्महत्या",
    # women's and children's safety
    "chhedkhani", "chhedkhaani", "chedkhani", "chhed chhad", "chhedchhad", "chedchad", "harass*", "molest*",
    "rape", "balatkar", "yaun shoshan", "dahej", "domestic violence", "gharelu hinsa",
    "छेडखानी", "छेडछाड", "उत्पीडन", "बलात्कार", "यौन शोषण", "दहेज", "घरेलू हिंसा",
    # disasters and people at risk
    "baadh", "badh ka paani", "flood*", "doob*", "dub gay*", "phanse", "phans gay*", "fanse", "trapped",
    "landslide", "दब गए", "dab gaye", "malbe me",
    "बाढ", "डूब*", "फंसे", "फंस गए", "मलबे",
    "fell into a well", "fell into an uncovered well", "कुएं में गिर*",
    "live electrical cable", "exposed live wire", "nadi ka paani badh*",
    "waiting outside with a knife", "threaten* with a knife",
    # life-threatening health events
    "maut", "mar gaya", "mar gayi", "mar gaye", "death", "died", "dead", "behosh", "unconscious",
    "saanp", "sanp", "snake*", "bijli gir*", "lightning", "gas leak*", "cylinder phat*", "blast", "visphot",
    "मौत", "मर गया", "मर गई", "मर गए", "बेहोश", "सांप", "बिजली गिर*", "विस्फोट", "गैस रिसाव",
]

_CRITICAL_KEYWORDS = [
    "live wire", "bijli ka taar", "taar toot*", "taar latak*", "tar latak*", "electrocut*", "sparking",
    "short circuit", "fire", "aag", "collaps*", "dengue", "epidemic", "emergency", "current lag*",
    "makaan gir*", "makan gir*", "deewar gir*", "diwar gir*", "chhat gir*", "building collaps*",
    "करंट", "तार टूट*", "तार लटक*", "डेंगू", "आग", "आपात*", "गिर गया", "गिर गई", "गिर गए",
    "मकान गिर*", "दीवार गिर*", "छत गिर*",
]

_HIGH_KEYWORDS = [
    "no water", "paani nahi", "pani nahi", "ganda paani", "ganda pani", "handpump", "hand pump",
    "3 mahine", "months", "transformer", "outage", "batti gul", "bijli nahi", "light nahi", "waterlogging",
    "jalbharav", "जलभराव", "पानी नहीं", "गंदा पानी", "हैंडपंप", "महीने", "महीनों", "ट्रांसफार्मर",
    "बिजली नहीं",
]

_MEDIUM_KEYWORDS = [
    "broken road", "sadak", "gaddha", "gaddhe", "pothole*", "drain*", "naali", "nali", "school", "teacher*",
    "anganwadi", "सडक", "गड्ढा", "गड्ढे", "नाली", "स्कूल", "आंगनवाडी",
]

_ROUTINE_KEYWORDS = [
    "certificate", "mutation", "record*", "ration", "streetlight", "दस्तावेज", "प्रमाणपत्र", "स्ट्रीटलाइट",
]


@lru_cache(maxsize=None)
def _compiled(keywords: tuple[str, ...]) -> tuple[tuple[str, re.Pattern], ...]:
    out = []
    for kw in keywords:
        stem = kw.endswith("*")
        phrase = kw.rstrip("*")
        pattern = bounded_pattern(phrase, prefix_ok=stem)
        out.append((phrase, re.compile(pattern)))
    return tuple(out)


_BEREAVEMENT_TERMS = frozenset({"maut", "mar gaya", "mar gayi", "mar gaye", "death", "died", "dead", "मौत", "मर गया", "मर गई", "मर गए"})
_FLOOD_TERMS = frozenset({"baadh", "badh ka paani", "flood", "बाढ"})
_ADMIN_DEATH_CLAIM_RX = re.compile(
    r"(?:vidhwa|widow|विधवा|निराश्रित|pension|पेंशन|पेंसन|varasat|वरासत|inheritance|death certificate|mrityu praman|मृत्यु प्रमाण)",
)
_RELIEF_CLAIM_RX = re.compile(r"(?:relief|compensation|muavza|मुआवजा|rahat|राहत)")


def _matches(keywords: list[str], text: str) -> list[str]:
    return [phrase for phrase, rx in _compiled(tuple(keywords)) if rx.search(text)]


def _filter_safety(matched: list[str], norm_text: str) -> list[str]:
    """Drop bereavement / flood-relief terms when they appear in purely administrative claims."""
    if not matched:
        return []
    out = list(matched)
    if _ADMIN_DEATH_CLAIM_RX.search(norm_text):
        out = [m for m in out if m not in _BEREAVEMENT_TERMS]
    if _RELIEF_CLAIM_RX.search(norm_text):
        out = [m for m in out if m not in _FLOOD_TERMS]
    return out


def safety_signals(text: str) -> list[str]:
    """Words that signal a threat to someone's safety (empty when there are none)."""
    norm = normalise_text(text)
    return _filter_safety(_matches(_SAFETY_KEYWORDS, norm), norm)[:5]


def score_urgency_and_sla(
    text_redacted: str,
    department_code: Optional[str] = None,
    category: Optional[str] = None,
    default_sla_days: int = 5,
    urgency_prior: Optional[int] = None,
) -> UrgencyPrediction:
    """Rule-based urgency (1-5) and SLA-day estimator with explicit signal tracking."""
    text = normalise_text(text_redacted)
    cat = normalise_text(category or "")

    safety = _filter_safety(_matches(_SAFETY_KEYWORDS, text), text)[:5]
    if safety:
        return UrgencyPrediction(
            urgency_score=5, sla_days=1, scoring_path=SCORING_PATH,
            signals_matched=[f"safety:{s}" for s in safety], safety_signals=safety,
        )

    tiers = (
        (_CRITICAL_KEYWORDS, 5, lambda: 1),
        (_HIGH_KEYWORDS, 4, lambda: min(default_sla_days, 2)),
        (_MEDIUM_KEYWORDS, 3, lambda: min(default_sla_days, 5)),
        (_ROUTINE_KEYWORDS, 2, lambda: max(default_sla_days, 5)),
    )
    # The citizen's words decide first; the category name is only a fallback signal.
    for source, prefix in ((text, ""), (cat, "category:")):
        if not source:
            continue
        for keywords, score, sla in tiers:
            matched = _matches(keywords, source)
            if matched:
                return UrgencyPrediction(
                    urgency_score=score, sla_days=sla(), scoring_path=SCORING_PATH,
                    signals_matched=[prefix + m for m in matched[:5]],
                )

    # Config-driven department urgency prior if no keyword matched
    effective_prior = urgency_prior if urgency_prior is not None else (
        4 if department_code == "POLICE_UP" else (3 if department_code in {"UPPCL_POWER", "HEALTH_CMO"} else 1)
    )
    if effective_prior >= 3:
        return UrgencyPrediction(
            urgency_score=min(5, effective_prior),
            sla_days=min(default_sla_days, 2),
            scoring_path=SCORING_PATH,
            signals_matched=[f"dept_prior:{department_code or 'config'}"],
        )

    return UrgencyPrediction(
        urgency_score=max(1, min(5, effective_prior)),
        sla_days=max(default_sla_days, 7) if effective_prior == 1 else default_sla_days,
        scoring_path=SCORING_PATH,
        signals_matched=["default_low"],
    )
