import re
import uuid

_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
_LATIN_RE = re.compile(r"[A-Za-z]")


def generate_ticket_id() -> str:
    """Generate a human-readable, collision-resistant ticket ID (SANKET-2026-XXXXXX)."""
    suffix = uuid.uuid4().hex[:6].upper()
    return f"SANKET-2026-{suffix}"


# Indian scripts other than Devanagari. Urdu (Perso-Arabic) is UP's second official language.
_SCRIPTS = (
    ("ur", re.compile(r"[\u0600-\u06FF\u0750-\u077F]")),
    ("bn", re.compile(r"[\u0980-\u09FF]")),
    ("pa", re.compile(r"[\u0A00-\u0A7F]")),
    ("gu", re.compile(r"[\u0A80-\u0AFF]")),
    ("or", re.compile(r"[\u0B00-\u0B7F]")),
    ("ta", re.compile(r"[\u0B80-\u0BFF]")),
    ("te", re.compile(r"[\u0C00-\u0C7F]")),
    ("kn", re.compile(r"[\u0C80-\u0CFF]")),
    ("ml", re.compile(r"[\u0D00-\u0D7F]")),
)


def detect_script_language(text: str) -> str:
    """Primary script: 'hi' Devanagari, 'en' Latin (incl. Hinglish), or another Indian script.

    Script, not language: Marathi or Nepali in Devanagari read as 'hi', which suits a UP
    deployment. Ties go to Devanagari.
    """
    counts = {"hi": len(_DEVANAGARI_RE.findall(text)), "en": len(_LATIN_RE.findall(text))}
    for code, pattern in _SCRIPTS:
        counts[code] = len(pattern.findall(text))
    best = max(counts, key=lambda k: (counts[k], k == "hi"))
    if counts[best] == 0:
        return "hi"
    if counts["hi"] and counts["hi"] >= counts[best]:
        return "hi"
    return best
