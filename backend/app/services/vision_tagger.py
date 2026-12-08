import base64
import io
import json
import time
from typing import Optional, Protocol

import httpx
from PIL import Image, ImageOps
from pydantic import BaseModel, Field

from app.core.config import first_configured_key, get_settings, is_configured_key
from app.services.json_reply import parse_json_reply
from app.core.tracing import estimate_tokens, record_ai_call_trace

# Used only when the provider reports no usage: a prompt plus one image (Groq counts an
# image as ~2,048 input tokens on Qwen3 vision models).
VISION_INPUT_TOKENS_ESTIMATE = 2300


class VisionCallError(RuntimeError):
    """Raised when image validation or Vision LLM tagging fails."""


class InvalidImageError(VisionCallError):
    """The upload is not a decodable image (a client error, not a provider failure)."""


class VisionTagResult(BaseModel):
    evidence_tags: list[str] = Field(default_factory=list)
    visible_signage: list[str] = Field(default_factory=list)
    confidence: float = Field(..., ge=0.0, le=1.0)
    model_version: str


class VisionTaggerClient(Protocol):
    model_version: str

    def tag_image(self, clean_jpeg_bytes: bytes) -> VisionTagResult:
        """Inspect EXIF-stripped civic image bytes and return structured evidence tags."""
        ...


def strip_exif_and_validate_image(image_bytes: bytes) -> bytes:
    """Validate image bytes and strip all EXIF/GPS/camera metadata via Pillow."""
    if not image_bytes:
        raise InvalidImageError("Uploaded image is empty")
    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            img.verify()
        with Image.open(io.BytesIO(image_bytes)) as img:
            oriented = ImageOps.exif_transpose(img).convert("RGB")
            buf = io.BytesIO()
            # Saving fresh RGB pixels without exif/icc_profile guarantees GPS/device metadata is stripped
            oriented.save(buf, format="JPEG", quality=90)
            return buf.getvalue()
    except Exception as exc:
        raise InvalidImageError(f"Invalid or unsupported image file: {exc}") from exc


class QwenVisionTaggerClient:
    """Vision LLM client targeting Qwen2.5-VL via OpenAI-compatible chat completions."""

    def __init__(
        self,
        api_key: str,
        api_url: str,
        model: str = "Qwen/Qwen2.5-VL-72B-Instruct",
        timeout_seconds: float = 25.0,
    ) -> None:
        self.api_key = api_key
        self.api_url = api_url
        self.model = model
        self.model_version = model
        self.timeout_seconds = timeout_seconds
        self.last_usage: dict[str, int] = {}

    def tag_image(self, clean_jpeg_bytes: bytes) -> VisionTagResult:
        if not is_configured_key(self.api_key):
            raise VisionCallError("VISION_API_KEY is not configured")

        b64 = base64.b64encode(clean_jpeg_bytes).decode("ascii")
        system_prompt = (
            "You are SANKET's civic-issue visual evidence tagger. "
            "Inspect the uploaded photo and emit ONLY valid JSON matching:\n"
            '{"evidence_tags": ["short_snake_case_tag"], "visible_signage": ["ward or civic sign text"], "confidence": 0.0-1.0}\n'
            "HARD CONSTRAINTS:\n"
            "1. Only describe civic infrastructure/environmental conditions (e.g. broken_handpump, pothole, waterlogging, unfinished_construction, exposed_wire).\n"
            "2. NEVER identify, describe, or extract faces, clothing, personal features of any person, license plates, or ID documents.\n"
            "3. Do NOT guess department codes or urgency scores — only tag what is visually evident.\n"
            "4. If the photo does not clearly depict a civic issue, set confidence <= 0.45."
        )

        payload = {
            "model": self.model,
            "temperature": 0.0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": "Extract civic evidence tags and visible civic signage from this image.",
                        },
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/jpeg;base64,{b64}"},
                        },
                    ],
                },
            ],
        }
        if "groq.com" in self.api_url and "qwen3" in self.model.lower():
            # Groq's Qwen3 models think out loud by default; keep only the answer.
            payload["reasoning_format"] = "hidden"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                resp = client.post(self.api_url, headers=headers, json=payload)
                resp.raise_for_status()
                data = resp.json()
                usage = data.get("usage") or {}
                self.last_usage = {
                    "input_tokens": int(usage.get("prompt_tokens", 0)),
                    "output_tokens": int(usage.get("completion_tokens", 0)),
                }
                raw_content = str(data["choices"][0]["message"]["content"])
            parsed = parse_json_reply(raw_content)
            tags = [str(t).strip() for t in (parsed.get("evidence_tags") or []) if str(t).strip()]
            signage = [
                str(s).strip() for s in (parsed.get("visible_signage") or []) if str(s).strip()
            ]
            conf = max(0.0, min(1.0, float(parsed.get("confidence", 0.0))))
            return VisionTagResult(
                evidence_tags=tags,
                visible_signage=signage,
                confidence=conf,
                model_version=self.model_version,
            )
        except Exception as exc:
            raise VisionCallError(f"Vision tagging failed: {exc}") from exc


def tag_civic_image(
    image_bytes: bytes,
    vision_client: Optional[VisionTaggerClient] = None,
) -> VisionTagResult:
    """Strip EXIF metadata and tag civic-issue visual evidence."""
    clean_bytes = strip_exif_and_validate_image(image_bytes)
    client = vision_client or get_vision_tagger_client()
    t0 = time.perf_counter()
    try:
        res = client.tag_image(clean_bytes)
        usage = getattr(client, "last_usage", None) or {}
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        record_ai_call_trace(
            call_type="vision",
            model_version=res.model_version,
            input_tokens=usage.get("input_tokens") or VISION_INPUT_TOKENS_ESTIMATE,
            output_tokens=usage.get("output_tokens") or estimate_tokens(",".join(res.evidence_tags)),
            latency_ms=elapsed_ms,
            success=True,
        )
        return res
    except Exception as exc:
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        record_ai_call_trace(
            call_type="vision",
            model_version=getattr(client, "model_version", "Qwen/Qwen2.5-VL-72B-Instruct"),
            input_tokens=VISION_INPUT_TOKENS_ESTIMATE,
            output_tokens=0,
            latency_ms=elapsed_ms,
            success=False,
            error_summary=str(exc),
        )
        raise


def get_vision_tagger_client() -> VisionTaggerClient:
    settings = get_settings()
    return QwenVisionTaggerClient(
        api_key=first_configured_key(settings.vision_api_key, settings.llm_api_key),
        api_url=settings.vision_api_url,
        model=settings.vision_model,
        timeout_seconds=settings.vision_timeout_seconds,
    )
