import re
import uuid

_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
_LATIN_RE = re.compile(r"[A-Za-z]")


def generate_ticket_id() -> str:
    """Generate a human-readable, collision-resistant ticket ID (SANKET-2026-XXXXXX)."""
    suffix = uuid.uuid4().hex[:6].upper()
    return f"SANKET-2026-{suffix}"


def detect_script_language(text: str) -> str:
    """Detect primary script in text: 'hi' for Devanagari, 'en' for Latin."""
    devanagari_count = len(_DEVANAGARI_RE.findall(text))
    latin_count = len(_LATIN_RE.findall(text))
    if devanagari_count > 0 and devanagari_count >= latin_count:
        return "hi"
    if latin_count > 0:
        return "en"
    return "hi"
