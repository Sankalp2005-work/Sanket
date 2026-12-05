import io
import json

from fastapi.testclient import TestClient
from PIL import Image

from app.api.intake import get_vision_dependency
from app.core.db import get_session_factory
from app.main import app
from app.models import AuditLog, Grievance
from app.services.canonicaliser import canonicalise_grievance
from app.services.vision_tagger import VisionCallError, VisionTagResult

client = TestClient(app)


def _make_sample_jpeg() -> bytes:
    img = Image.new("RGB", (64, 64), color=(120, 90, 40))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


class StubVisionClient:
    def __init__(self, tags: list[str], signage: list[str], confidence: float):
        self.tags = tags
        self.signage = signage
        self.confidence = confidence
        self.model_version = "qwen2.5-vl-stub"

    def tag_image(self, clean_jpeg_bytes: bytes) -> VisionTagResult:
        return VisionTagResult(
            evidence_tags=self.tags,
            visible_signage=self.signage,
            confidence=self.confidence,
            model_version=self.model_version,
        )


class FailingVisionClient:
    model_version = "qwen2.5-vl-failing"

    def tag_image(self, clean_jpeg_bytes: bytes) -> VisionTagResult:
        raise VisionCallError("Vision API 503")


class StubPhotoCanonicaliserLLM:
    model_version = "stub-photo-llm"

    def __init__(self) -> None:
        self.captured_prompts: list[str] = []

    def complete(self, messages):
        self.captured_prompts.append(json.dumps(messages))
        return json.dumps(
            {
                "department": "PWD_ROADS",
                "category": "Road Damage",
                "subcategory": "Pothole",
                "district": "Lucknow",
                "block": None,
                "summary": "Road pothole and waterlogging visible in uploaded photo.",
                "field_confidence": {
                    "department": 0.90,
                    "category": 0.89,
                    "district": 0.88,
                    "block": 0.40,
                },
            }
        )


def test_photo_intake_redacts_caption_passes_tags_and_low_conf_abstains():
    """Photo caption is redacted, civic tags feed canonicaliser, low tag confidence abstains."""
    img_bytes = _make_sample_jpeg()

    # 1. Confident photo with PII in caption
    stub_ok = StubVisionClient(
        tags=["deep_pothole", "waterlogging"],
        signage=["Lucknow Ward 12"],
        confidence=0.91,
    )
    app.dependency_overrides[get_vision_dependency] = lambda: stub_ok
    try:
        resp = client.post(
            "/grievances/photo",
            files={"photo": ("road.jpg", img_bytes, "image/jpeg")},
            data={"caption": "Ramesh Kumar phone 9876543210 road pothole in Lucknow."},
        )
    finally:
        app.dependency_overrides.clear()

    assert resp.status_code == 201
    body = resp.json()
    assert "Ramesh Kumar" not in body["redacted_text"]
    assert "9876543210" not in body["redacted_text"]
    assert "deep_pothole" in body["evidence_tags"]

    llm = StubPhotoCanonicaliserLLM()
    session_factory = get_session_factory()
    with session_factory() as session:
        ok = canonicalise_grievance(body["grievance_id"], session, llm_client=llm)
        assert ok is True
        assert "deep_pothole" in llm.captured_prompts[0]
        assert "9876543210" not in llm.captured_prompts[0]

    # 2. Low tag confidence (0.40) triggers abstention via shared router
    stub_low = StubVisionClient(tags=["unclear_blurry_photo"], signage=[], confidence=0.40)
    app.dependency_overrides[get_vision_dependency] = lambda: stub_low
    try:
        resp_low = client.post(
            "/grievances/photo",
            files={"photo": ("blur.png", img_bytes, "image/png")},
            data={"caption": "Lucknow issue"},
        )
    finally:
        app.dependency_overrides.clear()

    assert resp_low.status_code == 201
    low_id = resp_low.json()["grievance_id"]
    with session_factory() as session:
        canonicalise_grievance(low_id, session, llm_client=StubPhotoCanonicaliserLLM())
        g = session.get(Grievance, low_id)
        assert g is not None
        assert g.status.value == "abstained"
        abstain_audit = (
            session.query(AuditLog)
            .filter(AuditLog.grievance_id == low_id, AuditLog.action == "abstained")
            .first()
        )
        assert abstain_audit is not None
        assert "vision_tags" in abstain_audit.reason.lower()


def test_photo_intake_vision_failure_abstains_gracefully_with_ticket():
    """Vision API error still issues a ticket and abstains gracefully."""
    img_bytes = _make_sample_jpeg()
    app.dependency_overrides[get_vision_dependency] = lambda: FailingVisionClient()
    try:
        resp = client.post(
            "/grievances/photo",
            files={"photo": ("issue.jpg", img_bytes, "image/jpeg")},
            data={"caption": ""},
        )
    finally:
        app.dependency_overrides.clear()

    assert resp.status_code == 201
    body = resp.json()
    assert body["ticket_id"].startswith("SANKET-")
    assert body["status"] == "abstained"
    assert body["abstention_reason"] is not None
