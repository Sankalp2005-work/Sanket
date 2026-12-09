"""Start-up safety check for a real deployment.

With ``APP_ENV=production`` the API refuses to start while any error below is present, so
a demo setting cannot reach citizens by accident.

``APP_ENV=demo`` is for a public demo server with synthetic data (judges, trainings,
stakeholder walk-throughs): the same hardening (encryption key, database password, public
https URLs, signed webhooks, API docs off), but the developer outbox, the WhatsApp/phone
simulators and an open officer console are allowed and reported as warnings. The web app
shows a "demo, synthetic data" banner. Never collect real complaints on a demo server.

Run it by hand before deploying::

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


HOSTED_ENVS = {"production", "demo"}


def app_env(s: Settings) -> str:
    env = s.app_env.strip().lower()
    return env if env in HOSTED_ENVS else "development"


def check(s: Settings) -> DeployReport:
    r = DeployReport()
    err, warn = r.errors.append, r.warnings.append
    demo = app_env(s) == "demo"
    # In demo mode the demo switches are expected: report them, do not block.
    demo_ok = warn if demo else err
    if demo:
        warn("APP_ENV=demo: public demo with synthetic data. Do not collect real complaints here.")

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
    named = [item.strip().partition(":") for item in s.officer_access_keys.split(",") if item.strip()]
    from app.core.officer_auth import parse_accounts

    officer_accounts, account_problems = parse_accounts(s.officer_accounts)
    if not officer_key and not named and not officer_accounts:
        demo_ok("OFFICER_ACCESS_KEY is empty (and no OFFICER_ACCOUNTS): anyone could override, "
                "resolve and read complaints.")
    for problem in account_problems:
        err(problem)
    plain = [a.email for a in officer_accounts if not a.hashed]
    if plain:
        demo_ok("OFFICER_ACCOUNTS has plain-text passwords for " + ", ".join(plain)
                + ": store hashes made with python -m scripts.hash_officer_password.")
    if demo and not officer_accounts and s.demo_officer_email.strip() and s.demo_officer_password:
        warn(f"Demo officer sign-in is on ({s.demo_officer_email.strip()}); "
             "set OFFICER_ACCOUNTS to replace it.")
    elif officer_key and len(officer_key) < 24:
        err("OFFICER_ACCESS_KEY is shorter than 24 characters.")
    for name, sep, value in named:
        if not sep or not name.strip() or not value.strip():
            err("OFFICER_ACCESS_KEYS must be 'name:key, name:key'.")
        elif len(value.strip()) < 24:
            err(f"OFFICER_ACCESS_KEYS: the key for '{name.strip()}' is shorter than 24 characters.")
    names = [n.strip() for n, sep, _ in named if sep]
    if len(names) != len(set(names)):
        err("OFFICER_ACCESS_KEYS lists the same officer name twice.")
    if officer_key and named:
        warn("Both a shared OFFICER_ACCESS_KEY and named keys are set: actions with the shared key "
             "are audited under the typed officer ID. Remove the shared key once every officer has one.")
    if "sanket_dev_password" in s.database_url:
        err("DATABASE_URL still uses the development password.")

    # Demo switches
    if s.demo_outbox:
        demo_ok("DEMO_OUTBOX=true: the developer outbox shows message text including one-time codes, "
            "and the WhatsApp and phone simulators skip signature checks. Set DEMO_OUTBOX=false.")
    if not s.citizen_otp_required:
        demo_ok("CITIZEN_OTP_REQUIRED=false: anyone who knows a ticket number could confirm or reopen it.")

    # Webhooks must be authenticated
    if is_configured_key(s.twilio_auth_token):
        if not s.twilio_validate_signature:
            err("Twilio is configured but TWILIO_VALIDATE_SIGNATURE=false: forged calls would be accepted.")
        if not s.public_base_url.startswith("https://"):
            err("PUBLIC_BASE_URL must be the public https URL of the API (needed for Twilio signatures).")
    if s.intake_callback_enabled:
        from app.services.intake_callback import ready

        if not ready(s):
            err("INTAKE_CALLBACK_ENABLED needs signed Twilio credentials, a non-Indian Voice caller ID, "
                "a public HTTPS API base and valid pilot recipients for a non-production deployment.")
    if is_configured_key(s.whatsapp_token):
        if not is_configured_key(s.whatsapp_app_secret):
            err("WhatsApp is configured but WHATSAPP_APP_SECRET is empty: forged webhook calls would be accepted.")
        if not s.whatsapp_verify_token.strip():
            err("WHATSAPP_VERIFY_TOKEN is empty.")
    if s.sms_provider.strip().lower() == "httpsms":
        if len(s.httpsms_webhook_signing_key.strip()) < 16:
            err("SMS_PROVIDER=httpsms needs HTTPSMS_WEBHOOK_SIGNING_KEY (16+ characters): otherwise "
                "anyone could post fake SMS and missed calls.")
        if not is_configured_key(s.httpsms_api_key) or not s.httpsms_from.strip():
            err("SMS_PROVIDER=httpsms needs HTTPSMS_API_KEY and HTTPSMS_FROM (the linked phone's number).")
        if s.app_env.strip().lower() == "production":
            warn("SMS from a linked phone is person-to-person SMS: fine for a pilot, but a statewide "
                 "service must send through a DLT-registered header (SMS_PROVIDER=msg91).")

    # Public URLs
    for name, url in (("FRONTEND_ORIGIN", s.frontend_origin), ("PUBLIC_WEB_URL", s.public_web_url)):
        if _is_local(url):
            err(f"{name}={url} points at this machine; set the public https address.")
        elif not url.startswith("https://"):
            warn(f"{name} is not https.")

    # Degraded but safe
    if not is_configured_key(s.llm_api_key):
        warn("No LLM_API_KEY: complaints are routed by the offline Sentinel model only.")
    sms_otp = (s.sms_provider.strip().lower() == "msg91" and is_configured_key(s.msg91_auth_key)
               and bool(s.sms_sender_id.strip()) and bool(s.sms_template_otp.strip())) or (
        s.sms_provider.strip().lower() == "httpsms" and is_configured_key(s.httpsms_api_key)
        and bool(s.httpsms_from.strip()))
    if not is_configured_key(s.whatsapp_token) and not sms_otp:
        warn("Neither WhatsApp nor an SMS OTP template (SMS_TEMPLATE_OTP) is configured: one-time "
             "codes cannot be sent, so citizens confirm fixes by phone keypad only and the web "
             "confirmation stays locked.")
    elif not sms_otp:
        warn("No SMS OTP template: citizens without WhatsApp cannot verify on the web. "
             "Register SMS_TEMPLATE_OTP on DLT.")
    if s.sms_provider == "off":
        warn("SMS_PROVIDER=off: basic-phone users get no SMS receipt or reminders.")
    if s.loop_sweep_interval_minutes <= 0:
        warn("LOOP_SWEEP_INTERVAL_MINUTES=0: escalations and reminders run only when someone presses "
             "'Run sweep' on /loops. Set e.g. 60.")
    return r


def enforce_or_raise(s: Settings | None = None) -> DeployReport:
    """Raise RuntimeError on a hosted server (production/demo) with any error; return the report."""
    s = s or get_settings()
    report = check(s)
    if app_env(s) in HOSTED_ENVS and report.errors:
        lines = "\n  - ".join(report.errors)
        raise RuntimeError(f"Refusing to start with APP_ENV={app_env(s)}:\n  - {lines}")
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
