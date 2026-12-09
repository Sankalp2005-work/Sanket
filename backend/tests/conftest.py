"""Test-wide settings: the suite never calls a real AI provider.

backend/.env may hold a real provider key (e.g. Groq) for the live demo. Environment
variables take precedence over .env in pydantic-settings, so blanking them here keeps
every test offline, deterministic and free, whatever the developer's .env contains.
Tests that need a provider pass a stub client or set a key explicitly.
"""

import os

for _name in (
    "LLM_API_KEY",
    "ASR_API_KEY",
    "VISION_API_KEY",
    "EMBEDDING_API_KEY",
    "EMBEDDING_API_URL",
    "INDIC_ASR_API_URL",
    "LANGFUSE_PUBLIC_KEY",
    "LANGFUSE_SECRET_KEY",
    # India stack: Bhashini / Sarvam / MSG91 stay off unless a test stubs them.
    "BHASHINI_USER_ID",
    "BHASHINI_ULCA_API_KEY",
    "SARVAM_API_KEY",
    "MSG91_AUTH_KEY",
):
    os.environ[_name] = ""
os.environ["SMS_PROVIDER"] = "off"
# Officer routes open and no production start-up check, unless a test sets them.
os.environ["OFFICER_ACCESS_KEY"] = ""
os.environ["OFFICER_ACCESS_KEYS"] = ""
os.environ["OFFICER_ACCOUNTS"] = ""
os.environ["RATE_LIMIT_ENABLED"] = "false"
os.environ["APP_ENV"] = "development"
os.environ["EVAL_RUN_COOLDOWN_SECONDS"] = "0"
os.environ["INDIC_PROVIDER"] = "auto"

# Channels: no real WhatsApp/Twilio calls, notifications sent inline, OTP off unless a test
# turns it on, developer outbox on so tests can read the messages SANKET "sent".
for _name in ("WHATSAPP_TOKEN", "WHATSAPP_PHONE_NUMBER_ID", "WHATSAPP_APP_SECRET", "TWILIO_AUTH_TOKEN",
              "TWILIO_ACCOUNT_SID", "TWILIO_FROM_NUMBER", "PUBLIC_BASE_URL", "HANDOFF_NUMBER",
              "HTTPSMS_API_KEY", "HTTPSMS_FROM", "HTTPSMS_WEBHOOK_SIGNING_KEY"):
    os.environ[_name] = ""
os.environ["MESSAGING_SYNC"] = "true"
os.environ["DEMO_OUTBOX"] = "true"
os.environ["CITIZEN_OTP_REQUIRED"] = "false"
os.environ["TWILIO_VALIDATE_SIGNATURE"] = "false"
os.environ["INTAKE_CALLBACK_ENABLED"] = "false"
os.environ["INTAKE_CALLBACK_ALLOWED_NUMBERS"] = ""
# Verification call after "resolved": off so other tests see their own last message;
# tests/test_resolution_call.py turns it on.
os.environ["RESOLUTION_CALL_ENABLED"] = "false"

from app.core.config import get_settings  # noqa: E402

get_settings.cache_clear()
