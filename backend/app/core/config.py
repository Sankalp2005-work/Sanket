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

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
