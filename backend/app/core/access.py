"""Who may call which API.

Citizens never sign in: filing, tracking, Sahayak, the privacy notice and the WhatsApp and
phone webhooks are public (citizen actions on a complaint need the OTP token, and webhooks
check the provider's signature). Everything else is the officers' workspace.

When ``OFFICER_ACCESS_KEY`` is set (required with ``APP_ENV=production``), officer routes
need that key in the ``X-Officer-Key`` header. A citizen who just filed a complaint may
read it back (to see the AI's routing) with the receipt token returned at filing, which is
valid for that one complaint only.
"""

import hmac
import re

from fastapi import Request
from fastapi.responses import JSONResponse

from app.core.config import get_settings

OFFICER_HEADER = "X-Officer-Key"
RECEIPT_HEADER = "X-Receipt-Token"
OFFICER_KEY_REQUIRED = "officer_key_required"

# (methods, path pattern) open to everyone. Paths are as the API sees them (a reverse
# proxy strips its own prefix, e.g. /api).
_PUBLIC: tuple[tuple[frozenset[str], re.Pattern[str]], ...] = tuple(
    (frozenset(methods.split(",")), re.compile(pattern))
    for methods, pattern in (
        ("GET,HEAD", r"^/health$"),
        # Filing a complaint (web form, voice, photo) and its live triage preview.
        ("POST", r"^/grievances/(text|photo|voice|voice-transcript)$"),
        ("GET", r"^/grievances/meta/filters$"),
        ("POST", r"^/triage/preview$"),
        ("GET", r"^/triage/model-card$"),
        # Citizen tracking, OTP, feedback, erasure, Sahayak (actions check the OTP token).
        ("GET,POST", r"^/track/[^/]+(/.*)?$"),
        ("POST", r"^/sahayak/[^/]+/(start|turn)$"),
        ("GET", r"^/privacy/notice$"),
        ("GET", r"^/india/status$"),
        # Provider webhooks (Twilio signature / Meta app-secret checks inside).
        ("POST", r"^/voice/twilio/.+$"),
        ("GET,POST", r"^/whatsapp/webhook$"),
        # Demo-mode helpers refuse to work unless DEMO_OUTBOX=true (never in production).
        ("GET,POST,DELETE", r"^/dev/.+$"),
    )
)
_OWN_GRIEVANCE = re.compile(r"^/grievances/(\d+)$")


def officer_key_configured() -> bool:
    return bool(get_settings().officer_access_key.strip())


def is_public(method: str, path: str) -> bool:
    return any(method in methods and pattern.match(path) for methods, pattern in _PUBLIC)


def _matches(given: str | None, expected: str) -> bool:
    return bool(given) and hmac.compare_digest(given.strip().encode(), expected.encode())


def is_officer(request: Request) -> bool:
    expected = get_settings().officer_access_key.strip()
    if not expected:
        return True
    given = request.headers.get(OFFICER_HEADER)
    if not given:
        auth = request.headers.get("Authorization", "")
        given = auth[7:] if auth.lower().startswith("bearer ") else None
    return _matches(given, expected)


def receipt_token(grievance_id: int) -> str:
    """Lets whoever filed complaint ``grievance_id`` read it back; useless for any other."""
    from app.services.contact_vault import sign

    return sign(f"receipt:{grievance_id}")[:32]


def _receipt_ok(request: Request) -> bool:
    if request.method not in {"GET", "HEAD"}:
        return False
    m = _OWN_GRIEVANCE.match(request.url.path)
    return bool(m) and _matches(request.headers.get(RECEIPT_HEADER), receipt_token(int(m.group(1))))


async def officer_gate(request: Request, call_next):
    """HTTP middleware: officer routes need the officer key once one is configured."""
    if (
        request.method == "OPTIONS"
        or not officer_key_configured()
        or is_public(request.method, request.url.path)
        or _receipt_ok(request)
        or is_officer(request)
    ):
        return await call_next(request)
    return JSONResponse(
        status_code=401,
        content={"detail": "Officer access key required.", "code": OFFICER_KEY_REQUIRED},
    )
