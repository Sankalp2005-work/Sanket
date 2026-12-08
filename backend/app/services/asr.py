import time
from typing import Optional, Protocol

import httpx
from pydantic import BaseModel, Field

from app.core.config import first_configured_key, get_settings, is_configured_key
from app.core.tracing import estimate_tokens, record_ai_call_trace
from app.services.dialect_normaliser import normalise_dialect


class ASRCallError(RuntimeError):
    """Raised when ASR provider fails or audio cannot be transcribed."""


class ASRResult(BaseModel):
    raw_transcript: str
    normalized_transcript: str
    confidence: float = Field(..., ge=0.0, le=1.0)
    provider: str
    dialect_hint: str = "auto"
    applied_mappings: list[str] = Field(default_factory=list)


class ASRClient(Protocol):
    provider_name: str

    def transcribe(
        self,
        audio_bytes: bytes,
        filename: str,
        language_hint: str = "auto",
    ) -> tuple[str, float, str]:
        """Return (raw_transcript, confidence, provider_label)."""
        ...


class WhisperAndIndicASRClient:
    """Whisper large-v3 primary ASR with optional AI4Bharat IndicConformer dialect fallback."""

    def __init__(
        self,
        api_key: str,
        whisper_url: str,
        whisper_model: str = "whisper-large-v3",
        indic_url: str = "",
        timeout_seconds: float = 30.0,
    ) -> None:
        self.api_key = api_key
        self.whisper_url = whisper_url
        self.whisper_model = whisper_model
        self.indic_url = indic_url
        self.provider_name = whisper_model
        self.timeout_seconds = timeout_seconds

    def _call_endpoint(
        self,
        url: str,
        model: str,
        audio_bytes: bytes,
        filename: str,
        language_hint: str,
    ) -> tuple[str, float]:
        headers = {"Authorization": f"Bearer {self.api_key}"}
        files = {"file": (filename or "voice.wav", audio_bytes, "application/octet-stream")}
        data: dict[str, str] = {"model": model, "response_format": "verbose_json"}
        if language_hint in {"hi", "awadhi", "bhojpuri"}:
            data["language"] = "hi"

        with httpx.Client(timeout=self.timeout_seconds) as client:
            resp = client.post(url, headers=headers, files=files, data=data)
            resp.raise_for_status()
            payload = resp.json()

        text = str(payload.get("text", "")).strip()
        if not text:
            raise ASRCallError("ASR returned empty transcript")

        # Derive confidence from segment avg_logprob if verbose_json provides it
        conf = payload.get("confidence")
        if isinstance(conf, (int, float)):
            score = max(0.0, min(1.0, float(conf)))
        else:
            segments = payload.get("segments") or []
            if segments and isinstance(segments[0], dict) and "avg_logprob" in segments[0]:
                import math

                avg_lp = sum(float(s.get("avg_logprob", -0.3)) for s in segments) / len(segments)
                score = max(0.0, min(1.0, math.exp(avg_lp)))
            else:
                score = 0.85
        return text, round(score, 4)

    def transcribe(
        self,
        audio_bytes: bytes,
        filename: str,
        language_hint: str = "auto",
    ) -> tuple[str, float, str]:
        from app.services import indic_stack

        if not audio_bytes:
            raise ASRCallError("Audio payload is empty")
        indic = indic_stack.provider()
        if not is_configured_key(self.api_key) and not indic:
            raise ASRCallError("ASR_API_KEY is not configured (nor BHASHINI_* / SARVAM_API_KEY)")

        # India first: Bhashini (MeitY) or Sarvam, trained on Indian speech. Whisper stays
        # as the fallback when they fail or are not configured.
        primary_err: Optional[Exception] = None
        if indic and language_hint in {"auto", "hi", "awadhi", "bhojpuri", "en"}:
            try:
                t = indic_stack.transcribe(
                    audio_bytes, filename, "hi" if language_hint == "auto" else language_hint
                )
                return t.text, t.confidence, t.provider
            except indic_stack.IndicError as exc:
                primary_err = exc

        candidates: list[tuple[str, float, str]] = []
        if is_configured_key(self.api_key):
            try:
                txt, conf = self._call_endpoint(
                    self.whisper_url,
                    self.whisper_model,
                    audio_bytes,
                    filename,
                    language_hint,
                )
                candidates.append((txt, conf, self.whisper_model))
            except Exception as exc:
                primary_err = exc

        if self.indic_url and language_hint in {"awadhi", "bhojpuri"}:
            try:
                txt_i, conf_i = self._call_endpoint(
                    self.indic_url,
                    "ai4bharat-indicconformer",
                    audio_bytes,
                    filename,
                    language_hint,
                )
                candidates.append((txt_i, conf_i, "ai4bharat-indicconformer"))
            except Exception:
                pass

        if not candidates:
            raise ASRCallError(f"ASR transcription failed: {primary_err}")

        best = max(candidates, key=lambda c: c[1])
        return best


def transcribe_and_normalise_audio(
    audio_bytes: bytes,
    filename: str,
    language_hint: str = "auto",
    asr_client: Optional[ASRClient] = None,
) -> ASRResult:
    """Transcribe audio and conservatively normalise Awadhi/Bhojpuri dialect terms."""
    client = asr_client or get_asr_client()
    t0 = time.perf_counter()
    try:
        raw_text, confidence, provider = client.transcribe(
            audio_bytes=audio_bytes,
            filename=filename,
            language_hint=language_hint,
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        record_ai_call_trace(
            call_type="asr",
            model_version=provider,
            input_tokens=0,
            output_tokens=estimate_tokens(raw_text),
            latency_ms=elapsed_ms,
            success=True,
        )
    except Exception as exc:
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        record_ai_call_trace(
            call_type="asr",
            model_version=getattr(client, "provider_name", "whisper-large-v3"),
            latency_ms=elapsed_ms,
            success=False,
            error_summary=str(exc),
        )
        raise

    norm = normalise_dialect(raw_text)
    return ASRResult(
        raw_transcript=raw_text,
        normalized_transcript=norm.normalized_text,
        confidence=max(0.0, min(1.0, float(confidence))),
        provider=provider,
        dialect_hint=language_hint,
        applied_mappings=norm.applied_mappings,
    )


def get_asr_client() -> ASRClient:
    settings = get_settings()
    return WhisperAndIndicASRClient(
        api_key=first_configured_key(settings.asr_api_key, settings.llm_api_key),
        whisper_url=settings.asr_api_url,
        whisper_model=settings.asr_model,
        indic_url=settings.indic_asr_api_url,
    )
