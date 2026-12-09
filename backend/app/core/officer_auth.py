"""Officer sign-in with an email address and a password.

Accounts come from ``OFFICER_ACCOUNTS``: entries separated by ``;`` or new lines, each
``email|Display name|password``. The password should be a hash made with
``python -m scripts.hash_officer_password`` (``pbkdf2_sha256$rounds$salt$hash``); a plain
password is accepted on demo and development servers only (the production start-up check
refuses it).

On demo and development servers with no accounts configured, one demo officer exists so the
officer side can be shown: ``DEMO_OFFICER_EMAIL`` / ``DEMO_OFFICER_PASSWORD``. It never exists
with ``APP_ENV=production`` and never turns the officer gate on by itself.

A successful sign-in returns a session token, sent like the officer key (``X-Officer-Key``).
It is signed with the server's contact key, expires after ``OFFICER_SESSION_HOURS`` and stops
working when that officer's password changes.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import secrets
import time
from dataclasses import dataclass
from functools import lru_cache
from typing import Optional

from app.core.config import get_settings

TOKEN_PREFIX = "sk1."
HASH_SCHEME = "pbkdf2_sha256"
DEFAULT_ROUNDS = 310_000
_EMAIL = re.compile(r"^[^@\s|;]+@[^@\s|;]+\.[^@\s|;]+$")


@dataclass(frozen=True)
class OfficerAccount:
    email: str
    name: str
    secret: str  # a pbkdf2 hash, or a plain password (demo/development only)
    demo: bool = False

    @property
    def hashed(self) -> bool:
        return self.secret.startswith(HASH_SCHEME + "$")


def hash_password(password: str, rounds: int = DEFAULT_ROUNDS, salt: Optional[str] = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), rounds)
    return f"{HASH_SCHEME}${rounds}${salt}${base64.b64encode(digest).decode()}"


def _password_ok(account: OfficerAccount, password: str) -> bool:
    if not account.hashed:
        return hmac.compare_digest(account.secret.encode(), password.encode())
    try:
        _, rounds, salt, expected = account.secret.split("$", 3)
        rounds_n = int(rounds)
    except ValueError:
        return False
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), rounds_n)
    return hmac.compare_digest(base64.b64encode(digest).decode().encode(), expected.encode())


def parse_accounts(raw: str) -> tuple[list[OfficerAccount], list[str]]:
    """Accounts from the OFFICER_ACCOUNTS text, plus the problems found in it."""
    accounts: list[OfficerAccount] = []
    problems: list[str] = []
    for entry in re.split(r"[;\n]", raw or ""):
        entry = entry.strip()
        if not entry:
            continue
        parts = [p.strip() for p in entry.split("|")]
        if len(parts) != 3 or not all(parts):
            problems.append("OFFICER_ACCOUNTS entries must be 'email|Display name|password-hash'.")
            continue
        email, name, secret = parts
        if not _EMAIL.match(email):
            problems.append(f"OFFICER_ACCOUNTS: '{email}' is not an email address.")
            continue
        accounts.append(OfficerAccount(email.lower(), name, secret))
    emails = [a.email for a in accounts]
    if len(emails) != len(set(emails)):
        problems.append("OFFICER_ACCOUNTS lists the same email twice.")
    return accounts, problems


def configured_accounts() -> list[OfficerAccount]:
    return parse_accounts(get_settings().officer_accounts)[0]


def demo_account() -> Optional[OfficerAccount]:
    """The built-in demo officer: demo/development servers without configured accounts."""
    s = get_settings()
    if s.app_env.strip().lower() == "production" or configured_accounts():
        return None
    email, password = s.demo_officer_email.strip().lower(), s.demo_officer_password
    if not email or not password:
        return None
    return OfficerAccount(email, s.demo_officer_name.strip() or "Demo officer", password, demo=True)


def accounts() -> list[OfficerAccount]:
    demo = demo_account()
    return configured_accounts() + ([demo] if demo else [])


def find(email: str) -> Optional[OfficerAccount]:
    wanted = (email or "").strip().lower()
    return next((a for a in accounts() if a.email == wanted), None)


@lru_cache(maxsize=1)
def _dummy() -> OfficerAccount:
    return OfficerAccount("", "", hash_password("not-a-password", salt="sanket-dummy"))


def authenticate(email: str, password: str) -> Optional[OfficerAccount]:
    account = find(email)
    if account is None:
        # Spend about the same time on an unknown email as on a wrong password.
        _password_ok(_dummy(), password or "")
        return None
    return account if _password_ok(account, password or "") else None


# ----------------------------------------------------------------------------- session tokens
def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _fingerprint(account: OfficerAccount) -> str:
    return hashlib.sha256(account.secret.encode()).hexdigest()[:12]


def _sign(payload: str) -> str:
    from app.services.contact_vault import sign

    return sign("officer-session:" + payload)


def issue_token(account: OfficerAccount, now: Optional[float] = None) -> tuple[str, int]:
    """A session token for ``account`` and its expiry (unix seconds)."""
    now = time.time() if now is None else now
    expires = int(now + max(1.0, get_settings().officer_session_hours) * 3600)
    body = _b64(json.dumps({"sub": account.email, "fp": _fingerprint(account), "exp": expires},
                           separators=(",", ":")).encode())
    return f"{TOKEN_PREFIX}{body}.{_sign(body)}", expires


def verify_token(token: str, now: Optional[float] = None) -> Optional[OfficerAccount]:
    """The officer a session token belongs to, or None if it is forged, expired or stale."""
    if not token or not token.startswith(TOKEN_PREFIX):
        return None
    body, _, signature = token[len(TOKEN_PREFIX):].partition(".")
    if not body or not signature or not hmac.compare_digest(signature.encode(), _sign(body).encode()):
        return None
    try:
        claims = json.loads(_unb64(body))
    except (ValueError, UnicodeDecodeError):
        return None
    now = time.time() if now is None else now
    if not isinstance(claims, dict) or int(claims.get("exp", 0)) <= now:
        return None
    account = find(str(claims.get("sub", "")))
    if account is None or claims.get("fp") != _fingerprint(account):
        return None
    return account
