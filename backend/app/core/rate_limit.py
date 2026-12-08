"""Per-client rate limits on the public routes.

Citizens never sign in, so filing, the live preview, one-time codes, tracking and Sahayak
are open to anyone. These limits stop one client from flooding them (or burning the LLM
budget) while staying far above what a person, or a CSC operator filing for a queue of
villagers, does. Limits are per client address and route group, over a sliding minute.

Mobile networks in India put many phones behind one address (carrier NAT), so the limits
are generous; the proxy (nginx ``limit_req``) adds a coarse per-address cap in front.
Officers with a valid key and the provider webhooks (signed, from provider addresses) are
not limited here.

On by default with ``APP_ENV=production`` or ``demo``; ``RATE_LIMIT_ENABLED`` overrides.
State is in memory: one API worker, which is how SANKET runs.
"""

import math
import re
import threading
import time
from collections import deque

from fastapi import Request
from fastapi.responses import JSONResponse

from app.core.access import is_officer, officer_key_configured
from app.core.config import get_settings

RATE_LIMITED = "rate_limited"
WINDOW_SECONDS = 60.0
MAX_TRACKED_CLIENTS = 50_000

# (methods, path pattern, group, requests per minute per client address)
LIMITS: tuple[tuple[frozenset[str], re.Pattern[str], str, int], ...] = tuple(
    (frozenset(methods.split(",")), re.compile(pattern), group, per_minute)
    for methods, pattern, group, per_minute in (
        ("POST", r"^/grievances/(text|photo|voice|voice-transcript)$", "file", 12),
        ("POST", r"^/auth/login$", "login", 10),
        ("POST", r"^/triage/preview$", "preview", 90),
        ("POST", r"^/track/[^/]+/otp$", "otp", 10),
        ("POST", r"^/track/[^/]+/.+$", "track_action", 30),
        ("GET", r"^/track/.+$", "track", 120),
        ("POST", r"^/sahayak/[^/]+/(start|turn)$", "sahayak", 40),
    )
)

_hits: dict[tuple[str, str], deque[float]] = {}
_lock = threading.Lock()


def enabled() -> bool:
    s = get_settings()
    if s.rate_limit_enabled is not None:
        return bool(s.rate_limit_enabled)
    return s.app_env.strip().lower() in {"production", "demo"}


def _group(method: str, path: str) -> tuple[str, int] | None:
    for methods, pattern, group, per_minute in LIMITS:
        if method in methods and pattern.match(path):
            return group, per_minute
    return None


def _client(request: Request) -> str:
    # Behind nginx, uvicorn --proxy-headers has already put the real address here.
    return request.client.host if request.client else "unknown"


def check(client: str, group: str, per_minute: int, now: float | None = None) -> int:
    """Record one request. Returns 0 when allowed, else the seconds to wait."""
    now = time.monotonic() if now is None else now
    key = (group, client)
    with _lock:
        hits = _hits.get(key)
        if hits is None:
            if len(_hits) >= MAX_TRACKED_CLIENTS:
                _prune(now)
            hits = _hits[key] = deque()
        while hits and now - hits[0] >= WINDOW_SECONDS:
            hits.popleft()
        if len(hits) >= per_minute:
            return max(1, math.ceil(WINDOW_SECONDS - (now - hits[0])))
        hits.append(now)
        return 0


def _prune(now: float) -> None:
    for key in [k for k, v in _hits.items() if not v or now - v[-1] >= WINDOW_SECONDS]:
        del _hits[key]
    if len(_hits) >= MAX_TRACKED_CLIENTS:  # still full: start over rather than grow
        _hits.clear()


def reset() -> None:
    with _lock:
        _hits.clear()


async def rate_limit(request: Request, call_next):
    """HTTP middleware: 429 with Retry-After once a client exceeds its group's limit."""
    if request.method == "OPTIONS" or not enabled():
        return await call_next(request)
    hit = _group(request.method, request.url.path)
    if hit is None or (officer_key_configured() and is_officer(request)):
        return await call_next(request)
    group, per_minute = hit
    wait = check(_client(request), group, per_minute)
    if wait:
        return JSONResponse(
            status_code=429,
            headers={"Retry-After": str(wait)},
            content={
                "detail": f"बहुत सारे अनुरोध, {wait} सेकंड बाद फिर कोशिश करें। · "
                f"Too many requests, please try again in {wait} seconds.",
                "code": RATE_LIMITED,
            },
        )
    return await call_next(request)
