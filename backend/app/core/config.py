from functools import lru_cache
from typing import Optional
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from server-side environment variables."""

    app_name: str = "SANKET API"
    app_version: str = "0.1.0"
    database_url: str = ""
    database_url_unpooled: str = ""
    db_pool_size: int = 10
    db_max_overflow: int = 20
    db_connect_timeout: float = 3.0
    log_level: str = "INFO"
    redis_url: str = ""
    frontend_origin: str = "http://localhost:3000"
    # "production" turns on the start-up safety check (app/core/deploy_check.py): the API
    # refuses to start with demo settings, a missing encryption key or open officer routes.
    app_env: str = "development"
    # Officers' shared access key (X-Officer-Key). Empty: officer routes are open, which is
    # only acceptable on a developer machine. Make one: python -c "import secrets; print(secrets.token_urlsafe(32))"
    officer_access_key: str = ""
    # One key per named officer, "name:key, name:key": verified identity in the audit trail.
    officer_access_keys: str = ""
    # Officer sign-in with email + password: "email|Display name|hash; email|Name|hash".
    # Make a hash with: python -m scripts.hash_officer_password (see app/core/officer_auth.py).
    officer_accounts: str = ""
    officer_session_hours: float = 12.0
    # Built-in demo officer for APP_ENV=demo/development when OFFICER_ACCOUNTS is empty
    # (never active in production). Shown on the sign-in screen when the hint is on.
    demo_officer_email: str = "sanket.officer.demo@gmail.com"
    demo_officer_password: str = "Sanket@1076"
    demo_officer_name: str = "Demo officer (Lucknow)"
    demo_officer_hint: bool = True
    # Public-route rate limits: None = on for APP_ENV=production/demo, off in development.
    rate_limit_enabled: Optional[bool] = None

    llm_api_key: str = ""
    llm_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o-mini"
    # Only for reasoning models that accept it (e.g. openai/gpt-oss-* on Groq): low keeps
    # triage latency to about a second. Leave empty for models that do not.
    llm_reasoning_effort: str = ""
    # Optional second model on the same provider, used by the Sahayak voice assistant when the
    # main model fails or is rate limited (e.g. openai/gpt-oss-20b on Groq).
    llm_fallback_model: str = ""
    llm_timeout_seconds: float = 90.0
    embedding_api_url: str = ""
    embedding_api_key: str = ""
    embedding_model: str = "BAAI/bge-m3"
    # A CPU-only BGE-M3 (e.g. the Colab notebook without a GPU) takes ~7 s per call.
    embedding_timeout_seconds: float = 20.0
    asr_api_key: str = ""
    asr_api_url: str = "https://api.openai.com/v1/audio/transcriptions"
    asr_model: str = "whisper-large-v3"
    indic_asr_api_url: str = ""
    vision_api_key: str = ""
    vision_api_url: str = "https://api.openai.com/v1/chat/completions"
    vision_model: str = "Qwen/Qwen2.5-VL-72B-Instruct"
    vision_timeout_seconds: float = 90.0
    tts_api_url: str = ""
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_host: str = "https://cloud.langfuse.com"

    # Offline Sentinel model: dual-key verification of LLM decisions and local
    # fallback when the LLM is unreachable. Set SENTINEL_ENABLED=false to disable both.
    sentinel_enabled: bool = True
    # Minimum seconds between two POST /eval/run calls (one run at a time regardless).
    eval_run_cooldown_seconds: float = 15.0

    # --- Citizen channels: WhatsApp, phone line, OTP (see docs/DEMO_SETUP_WHATSAPP_PHONE.md)
    # Key for encrypting citizens' phone numbers at rest (Fernet). Empty: a development key
    # is generated once in .sanket/contact.key. Set a real one in any shared deployment.
    contact_encryption_key: str = ""
    # When true, confirming/reopening a fix and adding details via Sahayak need a one-time
    # code sent to the citizen's WhatsApp first.
    citizen_otp_required: bool = False
    # Meta WhatsApp Cloud API (free test number from developers.facebook.com).
    whatsapp_token: str = ""
    whatsapp_phone_number_id: str = ""
    whatsapp_verify_token: str = ""
    whatsapp_app_secret: str = ""
    whatsapp_api_version: str = "v23.0"
    # Shown to citizens as the number to message, e.g. +1 555 0100 (the test number).
    whatsapp_display_number: str = ""
    # Optional approved template for OTPs sent outside the 24-hour customer-service window.
    whatsapp_otp_template: str = ""
    whatsapp_otp_template_lang: str = "en_US"
    whatsapp_receipt_template: str = ""
    whatsapp_status_template: str = ""
    whatsapp_utility_template_lang: str = "hi"
    # Developer outbox: keep a copy of every outgoing message (shown at /demo/whatsapp) and
    # enable the WhatsApp simulator. Turn off in production.
    demo_outbox: bool = True
    # Send status updates in the request thread (tests) instead of a background thread.
    messaging_sync: bool = False
    # Twilio trial phone number (voice webhook). Only used to validate Twilio's signature.
    twilio_auth_token: str = ""
    # For "call me": Twilio calls the citizen (free on trial credit, no international call
    # from India to the US trial number). Account SID and the trial number in E.164.
    twilio_account_sid: str = ""
    twilio_from_number: str = ""
    twilio_validate_signature: bool = False
    # One automatic acknowledgement call after web filing, with separate voice consent.
    intake_callback_enabled: bool = False
    # Comma-separated test recipients. Required outside production.
    intake_callback_allowed_numbers: str = ""
    # Public https URL of this API (e.g. a cloudflared quick tunnel), for webhook signatures.
    public_base_url: str = ""
    # Where citizens open the web app, used in links inside messages.
    public_web_url: str = "http://localhost:3100"
    # Optional number a phone caller is transferred to when they ask for an officer.
    handoff_number: str = ""

    # --- Loop watchdog (app/services/loop_watchdog.py): escalate overdue complaints, remind
    # citizens who have not answered "is it fixed?", flag the ones a helpline agent must call.
    # Minutes between automatic sweeps; 0 = only on demand (POST /ops/loop-sweep).
    loop_sweep_interval_minutes: int = 0
    # Days after "resolved" before the 1st and 2nd reminder, and before a human callback.
    loop_reminder_days: str = "2,4"
    loop_callback_days: int = 7
    # Place an automated voice call for reminders to citizens who registered by phone.
    loop_voice_reminders: bool = True

    # --- India stack (docs/INDIA_STACK.md) ------------------------------------------------
    # Indian-language speech and translation: "bhashini" (Government of India, MeitY),
    # "sarvam" (Sarvam AI), "auto" (Bhashini if configured, else Sarvam) or "off".
    indic_provider: str = "auto"
    # Bhashini (ULCA): userID and ulcaApiKey from "My Profile" on bhashini.gov.in.
    bhashini_user_id: str = ""
    bhashini_ulca_api_key: str = ""
    bhashini_config_url: str = "https://meity-auth.ulcacontrib.org/ulca/apis/v0/model/getModelsPipeline"
    # MeitY's public pipeline; replace with the ID shown on the ULCA portal if it differs.
    bhashini_pipeline_id: str = "64392f96daac500b55c543cd"
    # Sarvam AI: api-subscription-key from dashboard.sarvam.ai.
    sarvam_api_key: str = ""
    sarvam_base_url: str = "https://api.sarvam.ai"
    sarvam_stt_model: str = "saaras:v4"
    sarvam_translate_model: str = "mayura:v1"

    # SMS through a DLT-registered sender (TRAI rules): needed for basic phones without
    # WhatsApp. "msg91", "httpsms" (a linked Android phone, for pilots and demos) or "off".
    # With msg91 each message type is a pre-approved DLT template.
    sms_provider: str = "off"
    msg91_auth_key: str = ""
    msg91_base_url: str = "https://control.msg91.com/api/v5/flow/"
    sms_sender_id: str = ""  # 6-letter DLT header, e.g. UPSNKT
    sms_template_receipt: str = ""  # MSG91 template IDs (linked to DLT template IDs)
    sms_template_status: str = ""
    sms_template_reminder: str = ""
    sms_template_otp: str = ""  # one-time code; DLT category "service implicit" (OTP)
    # Number citizens dial for the helpline, quoted in SMS (UP Jansunwai: 1076).
    helpline_number: str = "1076"

    # --- Linked phone (SMS_PROVIDER=httpsms): an Android phone with an ordinary Indian SIM
    # runs the open-source httpSMS app (httpsms.com) and becomes SANKET's local number.
    # Citizens SMS it (same commands as WhatsApp) or give it a missed call; SANKET replies by
    # SMS from that SIM, or calls back with the keypad menu when Twilio is set up.
    httpsms_api_key: str = ""
    httpsms_base_url: str = "https://api.httpsms.com"
    httpsms_from: str = ""  # the linked phone's number, e.g. +919XXXXXXXXX
    # Signing key chosen when creating the webhook in httpSMS (verifies its HS256 JWT).
    httpsms_webhook_signing_key: str = ""
    # Missed call to the linked phone: call back with the keypad menu if Twilio can reach the
    # number, otherwise reply by SMS. At most one answer per number per cooldown.
    missed_call_callback: bool = True
    missed_call_cooldown_minutes: int = 10
    # Verification call: when an officer marks a complaint resolved, SANKET rings the citizen
    # (Twilio, or the browser phone at /demo/phone in demo mode) and asks "is it really fixed?"
    # by keypad or voice. Yes closes it, no reopens it. One call per resolution.
    resolution_call_enabled: bool = True
    # Protect the linked SIM's daily SMS allowance (many Indian plans: 100 SMS a day).
    sms_daily_cap_per_number: int = 20
    sms_reply_max_chars: int = 480

    # DPDP Act 2023 / DPDP Rules 2025: who the citizen can contact about their data, and how
    # long a phone number is kept after the complaint is closed.
    data_fiduciary_name: str = "SANKET grievance service (prototype for UP Jansunwai / IGRS)"
    grievance_officer_contact: str = "privacy@sanket.example (Data Protection contact)"
    contact_retention_days: int = 90

    @field_validator("database_url", "database_url_unpooled")
    @classmethod
    def use_psycopg_for_postgres_urls(cls, url: str) -> str:
        if url.startswith(("postgresql://", "postgres://")):
            return "postgresql+psycopg://" + url.split("://", 1)[1]
        return url

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


_PLACEHOLDER_MARKERS = ("your_", "your-", "placeholder", "changeme", "xxxx")


def is_configured_key(value: str | None) -> bool:
    """True only for a real-looking secret: not empty and not a template placeholder."""
    if not value or not value.strip():
        return False
    lowered = value.strip().lower()
    return not any(marker in lowered for marker in _PLACEHOLDER_MARKERS)


def first_configured_key(*values: str | None) -> str:
    """The first real key among the candidates, or "" when none is configured.

    Lets ASR_API_KEY / VISION_API_KEY fall back to LLM_API_KEY even when they still hold
    the template placeholder (one provider key, e.g. Groq, serves all three).
    """
    for value in values:
        if is_configured_key(value):
            return value.strip()
    return ""


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
