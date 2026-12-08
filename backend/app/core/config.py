from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from server-side environment variables."""

    app_name: str = "SANKET API"
    app_version: str = "0.1.0"
    database_url: str = ""
    redis_url: str = ""
    frontend_origin: str = "http://localhost:3000"

    llm_api_key: str = ""
    llm_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o-mini"
    # Only for reasoning models that accept it (e.g. openai/gpt-oss-* on Groq): low keeps
    # triage latency to about a second. Leave empty for models that do not.
    llm_reasoning_effort: str = ""
    # Optional second model on the same provider, used by the Sahayak voice assistant when the
    # main model fails or is rate limited (e.g. openai/gpt-oss-20b on Groq).
    llm_fallback_model: str = ""
    embedding_api_url: str = ""
    embedding_api_key: str = ""
    embedding_model: str = "BAAI/bge-m3"
    asr_api_key: str = ""
    asr_api_url: str = "https://api.openai.com/v1/audio/transcriptions"
    asr_model: str = "whisper-large-v3"
    indic_asr_api_url: str = ""
    vision_api_key: str = ""
    vision_api_url: str = "https://api.openai.com/v1/chat/completions"
    vision_model: str = "Qwen/Qwen2.5-VL-72B-Instruct"
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_host: str = "https://cloud.langfuse.com"

    # Offline Sentinel model: dual-key verification of LLM decisions and local
    # fallback when the LLM is unreachable. Set SENTINEL_ENABLED=false to disable both.
    sentinel_enabled: bool = True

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
    # Public https URL of this API (e.g. a cloudflared quick tunnel), for webhook signatures.
    public_base_url: str = ""
    # Where citizens open the web app, used in links inside messages.
    public_web_url: str = "http://localhost:3100"
    # Optional number a phone caller is transferred to when they ask for an officer.
    handoff_number: str = ""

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
