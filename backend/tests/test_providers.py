"""Provider wiring: placeholder keys, offline behaviour, Groq-style retries, and the
key-free voice (browser dictation) and photo-caption paths."""

import io
import json
import uuid

import httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image

import app.services.llm_client as llm_mod
from app.api.intake import get_vision_dependency
from app.core.config import first_configured_key, get_settings, is_configured_key
from app.core.db import get_session_factory
from app.core.tracing import compute_call_cost_inr
from app.main import app
from app.models import AICallTrace, AuditLog, Grievance, GrievanceStatusEnum, InputModeEnum
from app.services.asr import get_asr_client
from app.services.canonicaliser import canonicalise_grievance
from app.services.llm_client import LLMCallError, OpenAICompatibleLLMClient
from app.services.vision_tagger import VisionCallError, VisionTagResult, get_vision_tagger_client

client = TestClient(app)


# --- keys -------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "value",
    ["", "   ", None, "your_llm_api_key_here", "your-groq-key", "PLACEHOLDER", "changeme"],
)
def test_placeholders_are_not_keys(value):
    assert not is_configured_key(value)


def test_real_looking_key_is_configured_and_fallback_skips_placeholders():
    assert is_configured_key("gsk_live_abc123")
    assert first_configured_key("your_asr_api_key_here", "gsk_live_abc123") == "gsk_live_abc123"
    assert first_configured_key("your_x", "") == ""


def test_one_llm_key_serves_asr_and_vision(monkeypatch):
    """A Groq key in LLM_API_KEY must reach ASR and vision even if their own vars hold placeholders."""
    monkeypatch.setenv("LLM_API_KEY", "gsk_live_abc123")
    monkeypatch.setenv("ASR_API_KEY", "your_asr_api_key_here")
    monkeypatch.setenv("VISION_API_KEY", "your_vision_api_key_here")
    get_settings.cache_clear()
    try:
        assert get_asr_client().api_key == "gsk_live_abc123"
        assert get_vision_tagger_client().api_key == "gsk_live_abc123"
    finally:
        get_settings.cache_clear()


# --- LLM client -----------------------------------------------------------------------


def _patch_transport(monkeypatch, handler):
    real_client = httpx.Client

    def factory(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return real_client(*args, **kwargs)

    monkeypatch.setattr(llm_mod.httpx, "Client", factory)
    monkeypatch.setattr(llm_mod.time, "sleep", lambda s: None)


def _ok(content: str = '{"ok": true}') -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "choices": [{"message": {"content": content}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 3},
        },
    )


def test_llm_client_waits_out_rate_limits(monkeypatch):
    calls = []

    def handler(request):
        calls.append(json.loads(request.content))
        if len(calls) < 3:
            return httpx.Response(429, headers={"retry-after": "1"}, json={"error": "rate"})
        return _ok()

    _patch_transport(monkeypatch, handler)
    llm = OpenAICompatibleLLMClient("gsk_live_abc", "https://api.groq.com/openai/v1", "openai/gpt-oss-120b",
                                    reasoning_effort="low")
    assert llm.complete([{"role": "user", "content": "hi"}]) == '{"ok": true}'
    assert len(calls) == 3
    assert calls[0]["reasoning_effort"] == "low"
    assert llm.last_usage == {"input_tokens": 10, "output_tokens": 3}


def test_llm_client_retries_without_json_mode_when_rejected(monkeypatch):
    calls = []

    def handler(request):
        body = json.loads(request.content)
        calls.append(body)
        if "response_format" in body:
            return httpx.Response(400, text='{"error": "response_format json_object not supported"}')
        return _ok()

    _patch_transport(monkeypatch, handler)
    llm = OpenAICompatibleLLMClient("gsk_live_abc", "https://example.test/v1", "some-model")
    assert llm.complete([{"role": "user", "content": "hi"}]) == '{"ok": true}'
    assert "response_format" not in calls[-1]
    assert "reasoning_effort" not in calls[0]


def test_llm_client_retries_without_json_mode_when_groq_rejects_the_json(monkeypatch):
    calls = []

    def handler(request):
        body = json.loads(request.content)
        calls.append(body)
        if "response_format" in body:
            return httpx.Response(400, json={"error": {"code": "json_validate_failed",
                                                       "failed_generation": "plain words"}})
        return _ok("plain words")

    _patch_transport(monkeypatch, handler)
    llm = OpenAICompatibleLLMClient("gsk_live_abc", "https://api.groq.com/openai/v1", "openai/gpt-oss-120b")
    assert llm.complete([{"role": "user", "content": "hi"}]) == "plain words"
    assert len(calls) == 2 and "response_format" not in calls[-1]


def test_live_call_client_does_not_wait_on_rate_limits(monkeypatch):
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(429, headers={"retry-after": "30"}, json={"error": "rate"})

    _patch_transport(monkeypatch, handler)
    llm = OpenAICompatibleLLMClient("gsk_live_abc", "https://api.groq.com/openai/v1", "m", rate_limit_retries=0)
    with pytest.raises(LLMCallError):
        llm.complete([{"role": "user", "content": "hi"}])
    assert len(calls) == 1


def test_eval_endpoint_defaults_to_offline_and_can_sample(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app

    r = TestClient(app).post("/eval/run?limit=20")
    assert r.status_code == 200
    body = r.json()
    assert body["gold_set_size"] == 20 and "Sample of 20/" in body["notes"] and "offline Sentinel" in body["notes"]


def test_without_a_key_the_sentinel_decides_and_no_failed_call_is_traced():
    unconfigured = OpenAICompatibleLLMClient("your_llm_api_key_here", "https://api.groq.com/openai/v1", "m")
    assert unconfigured.is_configured is False
    session_factory = get_session_factory()
    with session_factory() as db:
        g = Grievance(
            ticket_id=f"SANKET-PRV-{uuid.uuid4().hex[:6].upper()}",
            raw_text_redacted="Chinhat Lucknow mein handpump teen din se kharab hai, paani nahi aa raha",
            input_mode=InputModeEnum.text,
            language="hi",
            status=GrievanceStatusEnum.pending,
        )
        db.add(g)
        db.commit()
        gid = g.id
    try:
        with session_factory() as db:
            canonicalise_grievance(gid, db, llm_client=unconfigured)
        with session_factory() as db:
            g = db.get(Grievance, gid)
            actions = [a.action for a in db.query(AuditLog).filter(AuditLog.grievance_id == gid)]
            assert "llm_not_configured" in actions
            assert "canonicalisation_failed" not in actions
            assert g.department_id is not None
            failed = db.query(AICallTrace).filter(
                AICallTrace.grievance_id == gid, AICallTrace.success.is_(False)
            ).count()
            assert failed == 0
    finally:
        with session_factory() as db:
            db.query(AICallTrace).filter(AICallTrace.grievance_id == gid).delete()
            db.commit()


# --- browser dictation ------------------------------------------------------------------


def test_dictated_voice_complaint_runs_the_voice_pipeline():
    resp = client.post(
        "/grievances/voice-transcript",
        json={
            "transcript": "Hamar naam Ramesh hai, phone 9876501234. Chinhat Lucknow mein handpump kharab ba",
            "confidence": 0.91,
            "edited": False,
            "language_hint": "bhojpuri",
        },
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["transcription_confidence"] == 0.91
    assert "9876501234" not in body["redacted_text"]
    assert "[PHONE_REDACTED]" in body["redacted_text"]
    with get_session_factory()() as db:
        g = db.get(Grievance, body["grievance_id"])
        assert g.input_mode == InputModeEnum.voice
        assert g.language == "bhojpuri"
        # TestClient runs the background task: the complaint has been classified.
        assert g.status in (GrievanceStatusEnum.auto_routed, GrievanceStatusEnum.abstained)
        created = db.query(AuditLog).filter(
            AuditLog.grievance_id == g.id, AuditLog.action == "created"
        ).one()
        assert "dictated in the browser" in created.reason


def test_corrected_transcript_carries_no_recogniser_confidence():
    resp = client.post(
        "/grievances/voice-transcript",
        json={"transcript": "Varanasi mein bijli ka taar toot gaya hai", "confidence": 0.4, "edited": True},
    )
    assert resp.status_code == 201
    assert resp.json()["transcription_confidence"] is None


def test_empty_transcript_is_rejected():
    assert client.post("/grievances/voice-transcript", json={"transcript": "   "}).status_code == 422


# --- photo -------------------------------------------------------------------------------


def _jpeg() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (32, 32), color=(90, 90, 90)).save(buf, format="JPEG")
    return buf.getvalue()


class _DownVision:
    model_version = "vision-down"

    def tag_image(self, clean_jpeg_bytes: bytes) -> VisionTagResult:
        raise VisionCallError("Vision API 503")


def test_photo_with_caption_is_classified_when_vision_is_down():
    app.dependency_overrides[get_vision_dependency] = lambda: _DownVision()
    try:
        resp = client.post(
            "/grievances/photo",
            files={"photo": ("road.jpg", _jpeg(), "image/jpeg")},
            data={"caption": "Sultanpur Kurebhar mein sadak par bada gaddha hai, gaadi phans jaati hai"},
        )
    finally:
        app.dependency_overrides.clear()
    assert resp.status_code == 201, resp.text
    with get_session_factory()() as db:
        g = db.get(Grievance, resp.json()["grievance_id"])
        assert g.input_mode == InputModeEnum.photo
        assert g.tag_confidence is None
        assert g.department_id is not None  # classified from the caption
        actions = [a.action for a in db.query(AuditLog).filter(AuditLog.grievance_id == g.id)]
        assert "vision_unavailable" in actions


def test_undecodable_image_is_rejected_not_filed():
    resp = client.post(
        "/grievances/photo",
        files={"photo": ("fake.jpg", b"not an image at all", "image/jpeg")},
        data={"caption": "Lucknow handpump kharab"},
    )
    assert resp.status_code == 422


# --- cost and health ----------------------------------------------------------------------


def test_asr_cost_follows_the_model_price():
    groq = compute_call_cost_inr("asr", "whisper-large-v3", 0, 20)
    assert groq == pytest.approx(0.111 * 30 / 3600 * 85, abs=1e-6)
    assert compute_call_cost_inr("asr", "unknown-asr", 0, 20) == 0.25
    assert compute_call_cost_inr("canonicalise", "openai/gpt-oss-120b", 1_000_000, 0) == pytest.approx(0.33 * 85)


def test_missing_redis_does_not_degrade_health(monkeypatch):
    import app.api.health as health_mod

    monkeypatch.setattr(health_mod, "check_redis_health", lambda: {"status": "unhealthy", "detail": "refused"})
    data = client.get("/health").json()
    assert data["components"]["database"]["status"] == "healthy"
    assert data["status"] == "healthy"
    assert data["components"]["redis"]["optional"] == "true"


def test_json_reply_tolerates_fences_and_reasoning():
    from app.services.json_reply import parse_json_reply

    assert parse_json_reply('<think>a pothole, maybe</think>\n```json\n{"a": 1}\n```') == {"a": 1}
    assert parse_json_reply('Sure. {"a": [1, 2]} Hope this helps.') == {"a": [1, 2]}
    with pytest.raises(json.JSONDecodeError):
        parse_json_reply("no json here")
