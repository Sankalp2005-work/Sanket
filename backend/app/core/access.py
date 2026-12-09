"""Who may call which API.

Citizens never sign in: filing, tracking, Sahayak, the privacy notice and the WhatsApp and
phone webhooks are public (citizen actions on a complaint need the OTP token, and webhooks
check the provider's signature). Everything else is the officers' workspace.

When ``OFFICER_ACCESS_KEY`` is set (required with ``APP_ENV=production``), officer routes
need that key in the ``X-Officer-Key`` header. ``OFFICER_ACCESS_KEYS`` adds one key per
named officer (``name:key, name:key``): a named key also proves *who* acted, so overrides
and replies are audited under that name instead of the officer ID typed into the form. A citizen who just filed a complaint may
read it back (to see the AI's routing) with the receipt token returned at filing, which is
valid for that one complaint only. Officers may also sign in with an email and password
(``OFFICER_ACCOUNTS``, app/core/officer_auth.py): the session token they get is sent the same
way as a key and names them in the audit trail.
"""

import hmac
import re
from typing import Optional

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
        ("GET,HEAD", r"^/health(/live)?$"),
        # Officer sign-in (email + password) and what the sign-in screen offers.
        ("POST", r"^/auth/login$"),
        ("GET", r"^/auth/options$"),
        # Aggregate, cached public numbers for the home page (no complaint text, no names).
        ("GET", r"^/public/stats$"),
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
        ("POST", r"^/voice/twilio/(?!call-me$).+$"),
        ("GET,POST", r"^/whatsapp/webhook$"),
        # Linked phone (httpSMS): HS256 JWT checked inside; the status shows only the public number.
        ("POST", r"^/sms/httpsms/webhook$"),
        ("GET", r"^/sms/linked-phone$"),
        # Demo-mode helpers refuse to work unless DEMO_OUTBOX=true (never in production).
        ("GET,POST,DELETE", r"^/dev/.+$"),
    )
)
_OWN_GRIEVANCE = re.compile(r"^/grievances/(\d+)$")


def named_officer_keys() -> dict[str, str]:
    """``OFFICER_ACCESS_KEYS="sdm_chinhat:key1, je_jal_nigam_lko:key2"`` -> {key: name}."""
    keys: dict[str, str] = {}
    for item in get_settings().officer_access_keys.split(","):
        name, sep, key = item.strip().partition(":")
        if sep and name.strip() and key.strip():
            keys[key.strip()] = name.strip()
    return keys


def officer_key_configured() -> bool:
    """True when officer routes are closed: a shared key, named keys or officer accounts exist.

    The built-in demo officer (app/core/officer_auth.py) does not close them by itself."""
    from app.core.officer_auth import configured_accounts

    return (bool(get_settings().officer_access_key.strip()) or bool(named_officer_keys())
            or bool(configured_accounts()))


def is_public(method: str, path: str) -> bool:
    return any(method in methods and pattern.match(path) for methods, pattern in _PUBLIC)


def _matches(given: str | None, expected: str) -> bool:
    return bool(given) and hmac.compare_digest(given.strip().encode(), expected.encode())


def _given_key(request: Request) -> Optional[str]:
    given = request.headers.get(OFFICER_HEADER)
    if not given:
        auth = request.headers.get("Authorization", "")
        given = auth[7:] if auth.lower().startswith("bearer ") else None
    return given


def officer_identity(request: Request) -> Optional[str]:
    """The named officer whose key was sent; "" for the shared key; None for no valid key."""
    given = _given_key(request)
    if not given:
        return None
    if given.startswith("sk1."):
        from app.core.officer_auth import verify_token

        account = verify_token(given.strip())
        return account.name if account else None
    for key, name in named_officer_keys().items():
        if _matches(given, key):
            return name
    shared = get_settings().officer_access_key.strip()
    if shared and _matches(given, shared):
        return ""
    return None


def is_officer(request: Request) -> bool:
    if not officer_key_configured():
        return True
    return officer_identity(request) is not None


def officer_actor(request: Request, typed: Optional[str]) -> str:
    """Who to audit: the verified name of a named key, else the typed officer ID."""
    # A signed-in officer is named even on a development server with open routes.
    verified = officer_identity(request)
    return verified or (typed or "").strip() or "officer_1076_mvp"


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
