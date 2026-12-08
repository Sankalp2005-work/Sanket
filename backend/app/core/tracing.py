import uuid
from typing import Optional

from app.core.config import get_settings, is_configured_key
from app.core.db import get_session_factory
from app.models import AICallTrace

# Published list prices (USD per 1M tokens), converted at ~85 INR/USD for the cost meter.
# Groq prices from console.groq.com/docs/models (checked 8 Dec 2026); OpenAI from its price page.
# Free tiers bill ₹0 in practice; the meter shows what the same traffic costs on a paid tier.
USD_TO_INR = 85.0

MODEL_PRICING_PER_1M_USD: dict[str, tuple[float, float]] = {
    "gpt-4o-mini": (0.15, 0.60),
    "openai/gpt-oss-120b": (0.33, 0.71),  # Groq
    "openai/gpt-oss-20b": (0.17, 0.36),  # Groq
    "qwen/qwen3.8-27b": (0.80, 4.00),  # Groq vision (preview)
    "qwen/qwen2.5-vl-72b-instruct": (0.25, 0.75),
    "whisper-large-v3": (0.0, 0.0),
    "ai4bharat-indicconformer": (0.0, 0.0),
}

# Speech-to-text is billed per audio hour. A complaint voice note is assumed to be ~30 s,
# and Groq bills at least 10 s per request.
ASR_USD_PER_HOUR: dict[str, float] = {
    "whisper-large-v3": 0.111,  # Groq
    "whisper-large-v3-turbo": 0.04,  # Groq
    "whisper-1": 0.36,  # OpenAI ($0.006/min)
}
ASR_ASSUMED_CLIP_SECONDS = 30.0
ASR_DEFAULT_INR_PER_CLIP = 0.25


def estimate_tokens(text: str) -> int:
    """Rough char/4 token estimate when upstream client omits token counts."""
    return max(1, len(text) // 4) if text else 0


def compute_call_cost_inr(
    call_type: str,
    model_version: str,
    input_tokens: int,
    output_tokens: int,
) -> float:
    """Compute INR cost for an AI call from token usage or fixed per-media call rate."""
    key = model_version.strip().lower()
    if call_type == "asr":
        per_hour = ASR_USD_PER_HOUR.get(key)
        if per_hour is None:
            return ASR_DEFAULT_INR_PER_CLIP
        return round(per_hour * ASR_ASSUMED_CLIP_SECONDS / 3600.0 * USD_TO_INR, 6)
    if call_type == "vision":
        in_rate, out_rate = MODEL_PRICING_PER_1M_USD.get(key, (0.25, 0.75))
        token_cost = ((input_tokens * in_rate) + (output_tokens * out_rate)) / 1_000_000.0
        return round(max(0.03, token_cost * USD_TO_INR), 6)

    in_rate, out_rate = MODEL_PRICING_PER_1M_USD.get(key, (0.15, 0.60))
    usd = ((input_tokens * in_rate) + (output_tokens * out_rate)) / 1_000_000.0
    return round(usd * USD_TO_INR, 6)


def _send_to_langfuse(
    *,
    trace_id: str,
    call_type: str,
    model_version: str,
    grievance_id: Optional[int],
    input_tokens: int,
    output_tokens: int,
    latency_ms: float,
    cost_inr: float,
    success: bool,
    error_summary: Optional[str],
) -> Optional[str]:
    """Best-effort Langfuse SDK emission; never propagates exceptions to caller."""
    settings = get_settings()
    if (
        not settings.langfuse_public_key
        or not settings.langfuse_secret_key
        or not is_configured_key(settings.langfuse_public_key)
        or not is_configured_key(settings.langfuse_secret_key)
    ):
        return None

    from langfuse import Langfuse  # imported lazily

    client = Langfuse(
        public_key=settings.langfuse_public_key,
        secret_key=settings.langfuse_secret_key,
        host=settings.langfuse_host,
    )
    # Only pass grievance_id reference & telemetry — NEVER raw unredacted grievance text
    trace = client.trace(
        id=trace_id,
        name=f"sanket.{call_type}",
        metadata={
            "grievance_id": grievance_id,
            "cost_inr": cost_inr,
            "latency_ms": latency_ms,
            "success": success,
        },
    )
    trace.generation(
        name=call_type,
        model=model_version,
        usage={"input": input_tokens, "output": output_tokens},
        level="DEFAULT" if success else "ERROR",
        status_message=error_summary,
    )
    client.flush()
    return trace_id


def record_ai_call_trace(
    *,
    call_type: str,
    model_version: str,
    grievance_id: Optional[int] = None,
    input_tokens: int = 0,
    output_tokens: int = 0,
    latency_ms: float = 0.0,
    success: bool = True,
    error_summary: Optional[str] = None,
    persist_db: bool = True,
) -> float:
    """Fail-safe observability hook: records telemetry to Langfuse + local ai_call_traces.

    Returns computed INR cost. Never raises on tracing backend outages.
    """
    cost_inr = compute_call_cost_inr(
        call_type=call_type,
        model_version=model_version,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
    )
    trace_id = f"sanket-{uuid.uuid4().hex[:16]}"
    lf_id: Optional[str] = None

    try:
        lf_id = _send_to_langfuse(
            trace_id=trace_id,
            call_type=call_type,
            model_version=model_version,
            grievance_id=grievance_id,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            latency_ms=latency_ms,
            cost_inr=cost_inr,
            success=success,
            error_summary=error_summary[:300] if error_summary else None,
        )
    except Exception:
        # Tracing outages must NEVER block grievance intake or triage
        lf_id = None

    if persist_db:
        try:
            session_factory = get_session_factory()
            with session_factory() as session:
                session.add(
                    AICallTrace(
                        grievance_id=grievance_id,
                        call_type=call_type,
                        model_version=model_version,
                        input_tokens=input_tokens,
                        output_tokens=output_tokens,
                        latency_ms=round(latency_ms, 2),
                        cost_inr=cost_inr,
                        success=success,
                        error_summary=error_summary[:300] if error_summary else None,
                        langfuse_trace_id=lf_id or trace_id,
                    )
                )
                session.commit()
        except Exception:
            pass

    return cost_inr
