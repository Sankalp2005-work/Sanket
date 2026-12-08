import re
from typing import Literal
from pydantic import BaseModel, Field

EntityType = Literal[
    "aadhaar",
    "phone",
    "pan",
    "email",
    "voter_id",
    "bank_account",
    "name",
]


class DetectedEntity(BaseModel):
    entity_type: EntityType
    start: int
    end: int


class RedactionResult(BaseModel):
    redacted_text: str
    detected_entities: list[DetectedEntity] = Field(default_factory=list)
    counts_by_type: dict[str, int] = Field(default_factory=dict)


_PLACEHOLDERS: dict[EntityType, str] = {
    "aadhaar": "[AADHAAR_REDACTED]",
    "phone": "[PHONE_REDACTED]",
    "pan": "[PAN_REDACTED]",
    "email": "[EMAIL_REDACTED]",
    "voter_id": "[VOTER_ID_REDACTED]",
    "bank_account": "[BANK_ACCOUNT_REDACTED]",
    "name": "[NAME_REDACTED]",
}

_PRIORITY: dict[EntityType, int] = {
    "bank_account": 7,
    "aadhaar": 6,
    "pan": 5,
    "email": 4,
    "voter_id": 3,

    "phone": 2,
    "name": 1,
}

# Indian PAN (5 uppercase letters + 4 digits + 1 uppercase letter)
_PAN_RE = re.compile(r"\b([A-Z]{5}\d{4}[A-Z])\b")

# Email address
_EMAIL_RE = re.compile(r"\b([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})\b")

# Indian Voter ID / EPIC (3 uppercase letters + 7 digits)
_VOTER_ID_RE = re.compile(r"\b([A-Z]{3}\d{7})\b")

# Contextual Bank Account (9-18 digits) and IFSC code
_BANK_ACC_RE = re.compile(
    r"(?i)\b(?:a/c|acct|account|khata|खाता)\s*(?:no\.?|number|नंबर|संख्या)?\s*[:#-]?\s*(\d{9,18})\b"
)
_IFSC_RE = re.compile(r"\b([A-Z]{4}0[A-Z0-9]{6})\b")

# 12-digit Aadhaar (4-4-4 with optional space/hyphen, or continuous 12 digits)
_AADHAAR_RE = re.compile(r"(?<!\d)(\d{4}[\s-]?\d{4}[\s-]?\d{4})(?!\d)")

# Indian 10-digit mobile numbers starting with 6-9, optional +91 / 0 prefix,
# optional space/hyphen between 5+5 or 3+3+4 groups. Never matches 6-digit pincodes.
_PHONE_RE = re.compile(
    r"(?<!\d)(?:\+91[\s-]?|0)?([6-9]\d{9}|[6-9]\d{4}[\s-]\d{5}|[6-9]\d{2}[\s-]\d{3}[\s-]\d{4})(?!\d)"
)

# Contextual Hindi (Devanagari) name patterns
_HI_NAME_CONTEXT_RE = re.compile(
    r"(?:मेरा\s+नाम|नाम|श्री|श्रीमती|कुमारी)\s+([^\s,।.!?]+(?:\s+[^\s,।.!?]+){0,2})"
)
_HI_STOP_WORDS = {"है", "हूँ", "हूं", "को", "से", "का", "की", "के", "ने", "में", "पर", "और"}

# Contextual Latin/English name patterns
_EN_NAME_CONTEXT_RE = re.compile(
    r"(?i)\b(?:my\s+name\s+is|i\s+am|mera\s+naam|applicant\s+name|submitted\s+by|shri|smt\.?|kumari|mr\.?|mrs\.?|ms\.?)\s+([A-Za-z]+(?:\s+[A-Za-z]+)?)"
)
_EN_STOP_WORDS = {
    "hai", "hoon", "hu", "from", "in", "at", "on", "of", "the", "a", "an",
    "regarding", "about", "ward", "block", "district", "gram", "village",
}

# Curated Indian name gazetteer (first/last names) for standalone name detection
# without an external LLM call. Excludes civic/place terms like Nagar, Ward, etc.
_INDIAN_FIRST_NAMES = {
    "ramesh", "suresh", "mahesh", "rajesh", "mukesh", "dinesh", "rakesh",
    "anil", "sunil", "priya", "sunita", "anita", "kavita", "geeta", "seema",
    "amit", "sumit", "rohit", "rahul", "vikas", "deepak", "manoj", "vinod",
    "santosh", "ashok", "pradeep", "sanjay", "ajay", "vijay", "pankaj",
    "neha", "pooja", "ritu", "sita", "mohan", "sohan", "gopal", "ravi",
    "kiran", "rekha", "meena", "lakshmi", "savita", "kamla", "shanti",
    "lalit", "harish", "kamlesh", "rameshwar", "adarsh", "sankalp",
    "रमेश", "सुरेश", "महेश", "राजेश", "मुकेश", "दिनेश", "राकेश",
    "अनिल", "सुनील", "प्रिया", "सुनीता", "अनीता", "कविता", "गीता",
    "अमित", "सुमित", "रोहित", "राहुल", "विकास", "दीपक", "मनोज", "विनोद",
    "संतोष", "अशोक", "प्रदीप", "संजय", "अजय", "विजय", "पंकज",
}

_INDIAN_SURNAMES = {
    "kumar", "kumari", "sharma", "verma", "gupta", "singh", "yadav", "patel",
    "mishra", "tiwari", "tewari", "pandey", "shukla", "tripathi", "chauhan",
    "thakur", "srivastava", "chaudhary", "dubey", "dwivedi", "jaiswal",
    "maurya", "nishad", "kushwaha", "ansari", "khan", "ahmad", "ali",
    "कुमार", "कुमारी", "शर्मा", "वर्मा", "गुप्ता", "सिंह", "यादव", "पटेल",
    "मिश्रा", "तिवारी", "पांडे", "शुक्ला", "त्रिपाठी", "चौहान", "ठाकुर",
}

_GAZETTEER_RE = re.compile(
    r"(?<!\w)("
    + "|".join(re.escape(n) for n in sorted(_INDIAN_FIRST_NAMES, key=len, reverse=True))
    + r")(?:\s+("
    + "|".join(re.escape(s) for s in sorted(_INDIAN_SURNAMES, key=len, reverse=True))
    + r"))?(?!\w)",
    re.IGNORECASE,
)


def _trim_context_phrase(phrase: str, stop_words: set[str]) -> str:
    tokens = phrase.split()
    kept: list[str] = []
    for tok in tokens:
        if tok.lower() in stop_words:
            break
        kept.append(tok)
    return " ".join(kept)


def redact(text: str) -> RedactionResult:
    """Deterministically redact Aadhaar, phone numbers, and personal names locally."""
    candidates: list[DetectedEntity] = []

    # 1. Aadhaar
    for match in _AADHAAR_RE.finditer(text):
        digits_only = re.sub(r"\D", "", match.group(1))
        if len(digits_only) == 12 and len(set(digits_only)) > 1:
            candidates.append(
                DetectedEntity(entity_type="aadhaar", start=match.start(1), end=match.end(1))
            )

    # 2. Indian mobile numbers
    for match in _PHONE_RE.finditer(text):
        candidates.append(
            DetectedEntity(entity_type="phone", start=match.start(), end=match.end())
        )

    # 2b. PAN Card
    for match in _PAN_RE.finditer(text):
        candidates.append(
            DetectedEntity(entity_type="pan", start=match.start(1), end=match.end(1))
        )

    # 2c. Email address
    for match in _EMAIL_RE.finditer(text):
        candidates.append(
            DetectedEntity(entity_type="email", start=match.start(1), end=match.end(1))
        )

    # 2d. Voter ID (EPIC)
    for match in _VOTER_ID_RE.finditer(text):
        candidates.append(
            DetectedEntity(entity_type="voter_id", start=match.start(1), end=match.end(1))
        )

    # 2e. Contextual Bank Account & IFSC
    for match in _BANK_ACC_RE.finditer(text):
        candidates.append(
            DetectedEntity(entity_type="bank_account", start=match.start(1), end=match.end(1))
        )
    for match in _IFSC_RE.finditer(text):
        candidates.append(
            DetectedEntity(entity_type="bank_account", start=match.start(1), end=match.end(1))
        )

    # 3. Contextual Hindi names
    for match in _HI_NAME_CONTEXT_RE.finditer(text):
        trimmed = _trim_context_phrase(match.group(1), _HI_STOP_WORDS)
        if trimmed:
            start = match.start(1)
            candidates.append(
                DetectedEntity(entity_type="name", start=start, end=start + len(trimmed))
            )

    # 4. Contextual English/Hinglish names
    for match in _EN_NAME_CONTEXT_RE.finditer(text):
        trimmed = _trim_context_phrase(match.group(1), _EN_STOP_WORDS)
        if trimmed:
            start = match.start(1)
            candidates.append(
                DetectedEntity(entity_type="name", start=start, end=start + len(trimmed))
            )

    # 5. Gazetteer fallback for standalone Indian names
    for match in _GAZETTEER_RE.finditer(text):
        candidates.append(
            DetectedEntity(entity_type="name", start=match.start(), end=match.end())
        )

    # Resolve overlapping spans by priority (aadhaar > phone > name), then earliest start
    candidates.sort(key=lambda e: (-_PRIORITY[e.entity_type], e.start, -(e.end - e.start)))
    accepted: list[DetectedEntity] = []
    for cand in candidates:
        overlaps = any(not (cand.end <= ex.start or cand.start >= ex.end) for ex in accepted)
        if not overlaps:
            accepted.append(cand)

    accepted.sort(key=lambda e: e.start)

    # Build redacted text
    parts: list[str] = []
    cursor = 0
    counts: dict[str, int] = {"aadhaar": 0, "phone": 0, "pan": 0, "email": 0, "voter_id": 0, "bank_account": 0, "name": 0}
    for ent in accepted:
        parts.append(text[cursor : ent.start])
        parts.append(_PLACEHOLDERS[ent.entity_type])
        cursor = ent.end
        counts[ent.entity_type] += 1
    parts.append(text[cursor:])

    non_zero_counts = {k: v for k, v in counts.items() if v > 0}
    return RedactionResult(
        redacted_text="".join(parts),
        detected_entities=accepted,
        counts_by_type=non_zero_counts,
    )
