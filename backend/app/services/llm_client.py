import ast
import json
import re
from typing import Any, Protocol
import httpx

from app.core.config import get_settings

_JSON_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


def parse_llm_json_object(raw_text: str) -> dict[str, Any]:
    """Extract and parse a JSON object from model output, handling fences/wrappers."""
    cleaned = _JSON_FENCE_RE.sub("", raw_text).strip()
    if not cleaned.startswith("{") and "{" in cleaned:
        cleaned = cleaned[cleaned.find("{") :]
    try:
        parsed, _ = json.JSONDecoder().raw_decode(cleaned)
    except json.JSONDecodeError as exc:
        # Some lightweight local VLMs emit single-quoted Python dicts when asked for JSON
        last_brace = cleaned.rfind("}")
        candidate = cleaned[: last_brace + 1] if last_brace != -1 else cleaned
        try:
            parsed = ast.literal_eval(candidate)
        except (SyntaxError, ValueError):
            raise ValueError(f"Invalid JSON: {exc}") from exc
    if not isinstance(parsed, dict):
        raise ValueError(f"Expected JSON object, got {type(parsed).__name__}")
    return parsed


class LLMCallError(RuntimeError):
    """Raised when the upstream LLM API fails or is not configured."""


class LLMClient(Protocol):
    model_version: str

    def complete(self, messages: list[dict[str, str]]) -> str:
        """Send chat messages and return raw assistant text."""
        ...


class OpenAICompatibleLLMClient:
    """Thin provider-abstraction client using OpenAI-compatible chat completions."""

    def __init__(
        self,
        api_key: str,
        base_url: str,
        model: str,
        timeout_seconds: float = 15.0,
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.model_version = model
        self.timeout_seconds = timeout_seconds
        self.last_usage: dict[str, int] = {}

    def complete(self, messages: list[dict[str, str]]) -> str:
        if not self.api_key or self.api_key.startswith("your_"):
            raise LLMCallError("LLM_API_KEY is not configured")

        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.0,
            "response_format": {"type": "json_object"},
        }
        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                resp = client.post(url, headers=headers, json=payload)
                resp.raise_for_status()
                data = resp.json()
            usage = data.get("usage") or {}
            self.last_usage = {
                "input_tokens": int(usage.get("prompt_tokens", 0)),
                "output_tokens": int(usage.get("completion_tokens", 0)),
            }
            return str(data["choices"][0]["message"]["content"])
        except Exception as exc:
            self.last_usage = {}
            raise LLMCallError(f"LLM API request failed: {exc}") from exc


def get_llm_client() -> LLMClient:
    """Return configured LLM client instance."""
    settings = get_settings()
    return OpenAICompatibleLLMClient(
        api_key=settings.llm_api_key,
        base_url=settings.llm_base_url,
        model=settings.llm_model,
        timeout_seconds=settings.llm_timeout_seconds,
    )
