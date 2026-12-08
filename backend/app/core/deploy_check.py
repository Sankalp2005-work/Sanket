"""Start-up safety check for a real deployment.

With ``APP_ENV=production`` the API refuses to start while any error below is present, so
a demo setting cannot reach citizens by accident. Run it by hand before deploying::

    python -m app.core.deploy_check
"""

import sys
from dataclasses import dataclass, field
from urllib.parse import urlparse

from app.core.config import Settings, get_settings, is_configured_key


@dataclass
class DeployReport:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _is_local(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return host in {"", "localhost", "127.0.0.1", "0.0.0.0", "::1"}


def check(s: Settings) -> DeployReport:
    r = DeployReport()
    err, warn = r.errors.append, r.warnings.append

    # Keys and access
    key = s.contact_encryption_key.strip()
    if not key:
        err("CONTACT_ENCRYPTION_KEY is empty: phone numbers would be encrypted with a key that "
            "is lost when the container restarts. Make one with "
            "python -c \"from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())\"")
    else:
        try:
            from cryptography.fernet import Fernet

            Fernet(key.encode())
        except (ValueError, TypeError):
            err("CONTACT_ENCRYPTION_KEY is not a valid Fernet key (32 url-safe base64 bytes).")
    officer_key = s.officer_access_key.strip()
    if not officer_key:
        err("OFFICER_ACCESS_KEY is empty: anyone could override, resolve and read complaints.")
    elif len(officer_key) < 24:
        err("OFFICER_ACCESS_KEY is shorter than 24 characters.")
    if "sanket_dev_password" in s.database_url:
        err("DATABASE_URL still uses the development password.")

    # Demo switches
    if s.demo_outbox:
        err("DEMO_OUTBOX=true: the developer outbox shows message text including one-time codes, "
            "and the WhatsApp and phone simulators skip signature checks. Set DEMO_OUTBOX=false.")
    if not s.citizen_otp_required:
        err("CITIZEN_OTP_REQUIRED=false: anyone who knows a ticket number could confirm or reopen it.")

    # Webhooks must be authenticated
    if is_configured_key(s.twilio_auth_token):
        if not s.twilio_validate_signature:
            err("Twilio is configured but TWILIO_VALIDATE_SIGNATURE=false: forged calls would be accepted.")
        if not s.public_base_url.startswith("https://"):
            err("PUBLIC_BASE_URL must be the public https URL of the API (needed for Twilio signatures).")
    if is_configured_key(s.whatsapp_token):
        if not is_configured_key(s.whatsapp_app_secret):
            err("WhatsApp is configured but WHATSAPP_APP_SECRET is empty: forged webhook calls would be accepted.")
        if not s.whatsapp_verify_token.strip():
            err("WHATSAPP_VERIFY_TOKEN is empty.")

    # Public URLs
    for name, url in (("FRONTEND_ORIGIN", s.frontend_origin), ("PUBLIC_WEB_URL", s.public_web_url)):
        if _is_local(url):
            err(f"{name}={url} points at this machine; set the public https address.")
        elif not url.startswith("https://"):
            warn(f"{name} is not https.")

    # Degraded but safe
    if not is_configured_key(s.llm_api_key):
        warn("No LLM_API_KEY: complaints are routed by the offline Sentinel model only.")
    if not is_configured_key(s.whatsapp_token):
        warn("WhatsApp is not configured: one-time codes cannot be sent, so citizens confirm fixes "
             "by phone keypad only (and the web confirmation stays locked).")
    if s.sms_provider == "off":
        warn("SMS_PROVIDER=off: basic-phone users get no SMS receipt or reminders.")
    if s.loop_sweep_interval_minutes <= 0:
        warn("LOOP_SWEEP_INTERVAL_MINUTES=0: escalations and reminders run only when someone presses "
             "'Run sweep' on /loops. Set e.g. 60.")
    return r


def enforce_or_raise(s: Settings | None = None) -> DeployReport:
    """Raise RuntimeError in production when any error is present; return the report."""
    s = s or get_settings()
    report = check(s)
    if s.app_env.strip().lower() == "production" and report.errors:
        lines = "\n  - ".join(report.errors)
        raise RuntimeError(f"Refusing to start with APP_ENV=production:\n  - {lines}")
    return report


def main() -> int:
    report = check(get_settings())
    for e in report.errors:
        print(f"ERROR   {e}")
    for w in report.warnings:
        print(f"warning {w}")
    if not report.errors:
        print("OK: no blocking problems for a production deployment.")
    return 1 if report.errors else 0


if __name__ == "__main__":
    sys.exit(main())
