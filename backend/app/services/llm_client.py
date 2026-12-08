import ast
import json
import re
import time
from typing import Any, Protocol

import httpx

from app.core.config import first_configured_key, get_settings, is_configured_key


RATE_LIMIT_RETRIES = 3
MAX_RETRY_WAIT_SECONDS = 20.0


def _retry_after_seconds(resp: httpx.Response, cap: float = MAX_RETRY_WAIT_SECONDS) -> float:
    """Seconds to wait after a 429, from Retry-After when present (capped)."""
    try:
        wait = float(resp.headers.get("retry-after", "2"))
    except ValueError:
        wait = 2.0
    return max(0.5, min(cap, wait))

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
        reasoning_effort: str = "",
        rate_limit_retries: int = RATE_LIMIT_RETRIES,
        max_retry_wait_seconds: float = MAX_RETRY_WAIT_SECONDS,
    ) -> None:
        self.max_retry_wait_seconds = max_retry_wait_seconds
        # Background work (intake, eval) can wait out a per-minute rate limit; a live voice
        # call cannot, so Sahayak passes 0 and moves straight to its fallback model.
        self.rate_limit_retries = max(0, rate_limit_retries)
        self.api_key = api_key
        self.reasoning_effort = reasoning_effort.strip().lower()
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.model_version = model
        self.timeout_seconds = timeout_seconds
        self.last_usage: dict[str, int] = {}

    @property
    def is_configured(self) -> bool:
        """False when no real key is set: callers skip the network and go offline."""
        return is_configured_key(self.api_key)

    def complete(self, messages: list[dict[str, str]]) -> str:
        if not is_configured_key(self.api_key):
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
        if self.reasoning_effort:
            payload["reasoning_effort"] = self.reasoning_effort
        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                resp = client.post(url, headers=headers, json=payload)
                for _ in range(self.rate_limit_retries):
                    if resp.status_code != 429:
                        break
                    # Free tiers (e.g. Groq) rate-limit per minute: wait as told, then retry.
                    time.sleep(_retry_after_seconds(resp, self.max_retry_wait_seconds))
                    resp = client.post(url, headers=headers, json=payload)
                if resp.status_code == 400 and (
                    "response_format" in resp.text or "json_validate_failed" in resp.text
                ):
                    # Some OpenAI-compatible models reject JSON mode, and Groq rejects a reply
                    # that is not valid JSON (json_validate_failed). The prompt still asks for
                    # JSON and the caller's parser validates it, so retry once without JSON mode.
                    payload.pop("response_format", None)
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


def get_llm_client(
    rate_limit_retries: int = RATE_LIMIT_RETRIES,
    max_retry_wait_seconds: float = MAX_RETRY_WAIT_SECONDS,
) -> LLMClient:
    """Return configured LLM client instance."""
    settings = get_settings()
    return OpenAICompatibleLLMClient(
        api_key=first_configured_key(settings.llm_api_key),
        base_url=settings.llm_base_url,
        model=settings.llm_model,
        reasoning_effort=settings.llm_reasoning_effort,
        rate_limit_retries=rate_limit_retries,
        max_retry_wait_seconds=max_retry_wait_seconds,
        timeout_seconds=settings.llm_timeout_seconds,
    )
