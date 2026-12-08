import io
import json
import time

from fastapi.testclient import TestClient
from PIL import Image

from app.api.intake import get_asr_dependency, get_vision_dependency
from app.core.db import get_session_factory
from app.main import app
from app.models import Department, DomainConfig, DuplicateCluster, DuplicateClusterMember, Grievance
from app.services.canonicaliser import canonicalise_grievance
from app.services.domain_loader import activate_domain_config
from scripts.seed_demo import reset_and_seed_demo

client = TestClient(app)


class E2EStubLLM:
    def __init__(self, dept_code: str, conf: float = 0.92) -> None:
        self.dept_code = dept_code
        self.conf = conf
        self.model_version = "gpt-4o-mini-e2e"
        self.last_usage = {"input_tokens": 410, "output_tokens": 110}

    def complete(self, messages: list[dict[str, str]]) -> str:
        return json.dumps(
            {
                "department": self.dept_code,
                "category": "Water Supply",
                "subcategory": None,
                "district": "Lucknow",
                "block": "Chinhat",
                "summary": "Citizen complaint extracted in E2E test.",
                "field_confidence": {
                    "department": self.conf,
                    "category": self.conf,
                    "district": self.conf,
                    "block": self.conf,
                },
            }
        )


class E2EStubASR:
    provider_name = "whisper-large-v3-e2e"

    def transcribe(self, audio_bytes: bytes, filename: str, language_hint: str = "auto"):
        return "Hamar Lucknow Chinhat ma nal bigad ba.", 0.90, self.provider_name


class E2EStubVision:
    model_version = "qwen2.5-vl-e2e"

    def tag_image(self, clean_jpeg_bytes: bytes):
        from app.services.vision_tagger import VisionTagResult

        return VisionTagResult(
            evidence_tags=["broken_handpump", "waterlogging"],
            visible_signage=["Ward 12 Lucknow"],
            confidence=0.89,
            model_version=self.model_version,
        )


def test_full_e2e_demo_volume_and_failure_modes():
    """Exercise full 1,500-complaint demo seed, happy-path pipeline, failure modes, and latency."""
    session_factory = get_session_factory()
    with session_factory() as session:
        summary = reset_and_seed_demo(session)
    assert summary["grievances"] == 1500
    assert summary["ward12_cluster_members"] == 47
    assert summary["gold_cases"] == 150
    with session_factory() as session:
        # The seeded master must be the earliest member, as the deduplicator elects it,
        # so a live duplicate joins this cluster instead of starting a second one.
        ward12 = session.query(DuplicateCluster).filter(DuplicateCluster.member_count == 47).one()
        member_times = [
            g.created_at
            for g in session.query(Grievance)
            .join(DuplicateClusterMember, DuplicateClusterMember.grievance_id == Grievance.id)
            .filter(DuplicateClusterMember.cluster_id == ward12.id)
        ]
        assert session.get(Grievance, ward12.master_grievance_id).created_at == min(member_times)

    # 1. Text intake -> PII redaction -> canonicalise -> route -> override -> audit
    r_text = client.post(
        "/grievances/text",
        json={"text": "Phone 9876543210 Lucknow Chinhat ward 12 ka handpump kharab hai."},
    )
    assert r_text.status_code == 201
    gid = r_text.json()["grievance_id"]
    assert "9876543210" not in r_text.json()["redacted_text"]

    with session_factory() as session:
        ok = canonicalise_grievance(gid, session, llm_client=E2EStubLLM("JAL_NIGAM", 0.92))
        assert ok is True
        pwd = session.query(Department).filter(Department.code == "PWD_ROADS").first()
        assert pwd is not None
        pwd_id = pwd.id

    # Dashboard query timing at 1,500-row volume
    t0 = time.perf_counter()
    r_dash = client.get("/grievances?limit=25&offset=0")
    dash_ms = (time.perf_counter() - t0) * 1000.0
    assert r_dash.status_code == 200
    assert r_dash.json()["total"] >= 1500
    assert dash_ms < 2500.0

    # Override empty reason rejected, valid reason succeeds
    assert (
        client.patch(
            f"/grievances/{gid}/override",
            json={"new_department_id": pwd_id, "reason": "   "},
        ).status_code
        == 422
    )
    assert (
        client.patch(
            f"/grievances/{gid}/override",
            json={"new_department_id": pwd_id, "reason": "Multi-Department Split"},
        ).status_code
        == 200
    )

    # 2. Clusters, Heatmap, Trends, Spikes, Briefing, Eval, Cost Meter
    assert len(client.get("/clusters").json()) >= 1
    assert len(client.get("/districts/heatmap").json()["districts"]) >= 5
    assert len(client.get("/analytics/trends").json()) >= 1
    assert len(client.get("/analytics/spikes").json()) >= 1
    assert "briefing_hi" in client.get("/analytics/briefing").json()
    assert client.get("/eval/scorecard").json()["gold_set_size"] == 150
    assert client.get("/analytics/cost-meter?window_hours=24").json()["complaints_processed"] >= 100
    assert client.get("/analytics/cost-meter?window_hours=168").json()["complaints_processed"] >= 1500

    # 3. Voice & Photo intake
    app.dependency_overrides[get_asr_dependency] = lambda: E2EStubASR()
    app.dependency_overrides[get_vision_dependency] = lambda: E2EStubVision()
    try:
        r_voice = client.post(
            "/grievances/voice",
            files={"audio": ("awadhi.wav", b"RIFF0000WAVEfmt ", "audio/wav")},
            data={"language_hint": "awadhi"},
        )
        assert r_voice.status_code == 201

        buf = io.BytesIO()
        Image.new("RGB", (32, 32), color=(10, 20, 30)).save(buf, format="JPEG")
        r_photo = client.post(
            "/grievances/photo",
            files={"photo": ("civic.jpg", buf.getvalue(), "image/jpeg")},
            data={"caption": "Ward 12 waterlogging"},
        )
        assert r_photo.status_code == 201
    finally:
        app.dependency_overrides.clear()

    # 4. Failure modes: unsupported photo extension, unconfigured LLM outage
    r_bad_img = client.post(
        "/grievances/photo",
        files={"photo": ("bad.exe", b"MZ...", "application/octet-stream")},
    )
    assert r_bad_img.status_code == 422

    # Unconfigured LLM outage abstains honestly rather than crashing
    r_fail_text = client.post(
        "/grievances/text",
        json={"text": "Ambiguous text when LLM key is missing."},
    )
    assert r_fail_text.status_code == 201
    fail_gid = r_fail_text.json()["grievance_id"]
    with session_factory() as session:
        # Placeholder key -> LLM unreachable -> offline Sentinel; vague text with no
        # district can never clear the confidence gate, so it still abstains cleanly.
        canonicalise_grievance(fail_gid, session)
        g_fail = session.get(Grievance, fail_gid)
        assert g_fail is not None and g_fail.status.value == "abstained"

    # Live triage preview: redacts PII, explains, and never persists anything
    r_prev = client.post(
        "/triage/preview",
        json={"text": "Mera naam Ramesh Kumar, phone 9876501234. Lucknow mein handpump kharab hai."},
    )
    assert r_prev.status_code == 200
    prev = r_prev.json()
    assert "9876501234" not in prev["redacted_text"] and "Ramesh" not in prev["redacted_text"]
    assert prev["department"]["code"] == "JAL_NIGAM"
    assert prev["district"]["district"] == "Lucknow"
    assert abs(sum(d["probability"] for d in prev["ranking"]) - 1.0) < 1e-3
    assert any(e["token"] == "handpump" for e in prev["evidence"])
    assert client.get("/triage/model-card").json()["train_examples"] > 0

    # 5. Live Domain Switch (1076 -> UP Tourism -> restore 1076)
    configs = client.get("/admin/domain-configs").json()
    tourism = next(c for c in configs if c["domain_name"] == "up_tourism")
    jansunwai = next(c for c in configs if c["domain_name"] == "jansunwai_1076")
    try:
        r_sw = client.post(f"/admin/domain-configs/{tourism['id']}/activate")
        assert r_sw.status_code == 200
        assert r_sw.json()["is_active"] is True
    finally:
        with session_factory() as session:
            activate_domain_config(jansunwai["id"], session)
