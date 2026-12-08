from pydantic import BaseModel

# Deterministic keyword-router baseline (no AI call, no abstention).
_KEYWORD_DICT: dict[str, list[str]] = {
    "JAL_NIGAM": [
        "handpump", "paani", "water", "nal", "pipeline", "tanki", "drain",
        "sewer", "पानी", "हैंडपंप", "पेयजल", "जल", "सीवर",
    ],
    "PWD_ROADS": [
        "sadak", "road", "pothole", "gaddha", "bridge", "pul", "culvert",
        "waterlogging", "सड़क", "गड्ढा", "पुल", "जलभराव",
    ],
    "UPPCL_POWER": [
        "bijli", "electricity", "power", "transformer", "taar", "wire", "meter",
        "billing", "outage", "बिजली", "ट्रांसफार्मर", "तार", "मीटर",
    ],
    "HEALTH_CMO": [
        "hospital", "doctor", "medicine", "dawai", "phc", "chc", "ambulance",
        "dengue", "अस्पताल", "डॉक्टर", "दवा", "डेंगू",
    ],
    "EDUCATION_BSA": [
        "school", "teacher", "master", "anganwadi", "midday", "scholarship",
        "स्कूल", "विद्यालय", "शिक्षक", "आंगनवाड़ी",
    ],
    "REVENUE_DM": [
        "land", "mutation", "lekhpal", "tehsil", "certificate", "ration",
        "encroachment", "जमीन", "भूमि", "लेखपाल", "तहसील", "राशन", "प्रमाणपत्र",
    ],
    "POLICE_UP": [
        "police", "thana", "fir", "daroga", "chori", "theft", "harassment",
        "dhamki", "पुलिस", "थाना", "चोरी", "एफआईआर", "धमकी",
    ],
    "SOCIAL_WELFARE": [
        "pension", "widow", "vidhwa", "divyang", "scholarship", "chhatravritti",
        "पेंशन", "विधवा", "दिव्यांग", "छात्रवृत्ति",
    ],
    "NAGAR_NIGAM": [
        "nagar nigam", "garbage", "kooda", "kachra", "safai", "stray", "sulabh",
        "नगर निगम", "कूड़ा", "कचरा", "सफाई", "आवारा",
    ],
    "RURAL_DEV": [
        "awas", "manrega", "mgnrega", "panchayat", "pradhan", "job card",
        "आवास", "मनरेगा", "पंचायत", "प्रधान",
    ],
}

_DEFAULT_FALLBACK_ORDER = [
    "JAL_NIGAM",
    "PWD_ROADS",
    "UPPCL_POWER",
    "HEALTH_CMO",
    "EDUCATION_BSA",
    "REVENUE_DM",
    "POLICE_UP",
    "SOCIAL_WELFARE",
    "NAGAR_NIGAM",
    "RURAL_DEV",
]


class BaselinePrediction(BaseModel):
    predicted_department: str
    top3_departments: list[str]
    matched_hits: int


def baseline_keyword_route(text: str) -> BaselinePrediction:
    """Simple keyword-matching router with NO abstention (always guesses)."""
    lowered = text.lower()
    scores: dict[str, int] = {}
    for dept, kws in _KEYWORD_DICT.items():
        scores[dept] = sum(1 for kw in kws if kw in lowered)

    ranked = sorted(
        _DEFAULT_FALLBACK_ORDER,
        key=lambda code: (-scores[code], _DEFAULT_FALLBACK_ORDER.index(code)),
    )
    best = ranked[0]
    return BaselinePrediction(
        predicted_department=best,
        top3_departments=ranked[:3],
        matched_hits=scores[best],
    )
