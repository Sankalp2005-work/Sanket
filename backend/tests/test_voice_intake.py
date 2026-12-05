import json

from fastapi.testclient import TestClient

from app.api.intake import get_asr_dependency
from app.core.db import get_session_factory
from app.main import app
from app.models import AuditLog, Grievance
from app.services.asr import ASRCallError
from app.services.canonicaliser import canonicalise_grievance
from app.services.dialect_normaliser import normalise_dialect

client = TestClient(app)


class StubASRClient:
    def __init__(self, transcript: str, confidence: float, provider: str = "whisper-large-v3-stub"):
        self.transcript = transcript
        self.confidence = confidence
        self.provider_name = provider

    def transcribe(self, audio_bytes: bytes, filename: str, language_hint: str = "auto"):
        return self.transcript, self.confidence, self.provider_name


class FailingASRClient:
    provider_name = "failing-asr"

    def transcribe(self, audio_bytes: bytes, filename: str, language_hint: str = "auto"):
        raise ASRCallError("ASR endpoint timeout")


class StubCanonicaliserLLM:
    model_version = "stub-voice-llm"

    def complete(self, messages):
        return json.dumps(
            {
                "department": "JAL_NIGAM",
                "category": "Handpump Repair",
                "subcategory": None,
                "district": "Lucknow",
                "block": "Chinhat",
                "summary": "Awadhi voice complaint about broken handpump in Lucknow.",
                "field_confidence": {
                    "department": 0.93,
                    "category": 0.91,
                    "district": 0.90,
                    "block": 0.85,
                },
            }
        )


def test_dialect_normaliser_conservative_mapping():
    res = normalise_dialect("Hamar gaon ma nal bigad ba, Lucknow Chinhat.")
    assert "handpump kharab hai" in res.normalized_text
    assert "Lucknow Chinhat" in res.normalized_text


def test_voice_intake_redacts_transcript_and_low_conf_triggers_abstention():
    """Voice transcript runs through PII redactor and low ASR confidence forces abstention."""
    stub_high = StubASRClient(
        "Mera naam Ramesh Kumar, phone 9876543210, hamar gaon ma nal bigad ba Lucknow mein.",
        confidence=0.92,
    )
    app.dependency_overrides[get_asr_dependency] = lambda: stub_high
    try:
        resp = client.post(
            "/grievances/voice",
            files={"audio": ("sample.wav", b"RIFF0000WAVEfmt ", "audio/wav")},
            data={"language_hint": "awadhi"},
        )
    finally:
        app.dependency_overrides.clear()

    assert resp.status_code == 201
    data = resp.json()
    assert data["ticket_id"].startswith("SANKET-")
    assert "Ramesh Kumar" not in data["redacted_text"]
    assert "9876543210" not in data["redacted_text"]
    assert "[NAME_REDACTED]" in data["redacted_text"]
    assert "[PHONE_REDACTED]" in data["redacted_text"]
    assert "handpump kharab hai" in data["redacted_text"]

    # Now test low transcription confidence (0.35) pushes routing to abstention even with confident LLM
    stub_low = StubASRClient("Garbled audio... nal... Lucknow", confidence=0.35)
    app.dependency_overrides[get_asr_dependency] = lambda: stub_low
    try:
        resp_low = client.post(
            "/grievances/voice",
            files={"audio": ("noisy.ogg", b"OggS0000", "audio/ogg")},
            data={"language_hint": "awadhi"},
        )
    finally:
        app.dependency_overrides.clear()

    assert resp_low.status_code == 201
    low_id = resp_low.json()["grievance_id"]

    session_factory = get_session_factory()
    with session_factory() as session:
        canonicalise_grievance(low_id, session, llm_client=StubCanonicaliserLLM())
        g = session.get(Grievance, low_id)
        assert g is not None
        assert g.status.value == "abstained"
        abstain_audit = (
            session.query(AuditLog)
            .filter(AuditLog.grievance_id == low_id, AuditLog.action == "abstained")
            .first()
        )
        assert abstain_audit is not None
        assert "transcription" in abstain_audit.reason.lower()


def test_voice_intake_asr_failure_abstains_gracefully_with_ticket():
    """ASR failure still issues a tracked ticket ID and abstains gracefully."""
    app.dependency_overrides[get_asr_dependency] = lambda: FailingASRClient()
    try:
        resp = client.post(
            "/grievances/voice",
            files={"audio": ("broken.mp3", b"ID3...", "audio/mpeg")},
            data={"language_hint": "bhojpuri"},
        )
    finally:
        app.dependency_overrides.clear()

    assert resp.status_code == 201
    body = resp.json()
    assert body["ticket_id"].startswith("SANKET-")
    assert body["status"] == "abstained"
    assert body["abstention_reason"] is not None
