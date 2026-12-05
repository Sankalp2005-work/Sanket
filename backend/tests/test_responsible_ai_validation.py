import json
import re
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.db import get_session_factory
from app.main import app
from app.models import AICallTrace, AuditLog, Grievance
from app.services.canonicaliser import canonicalise_grievance

client = TestClient(app)

REPO_ROOT = Path(__file__).resolve().parents[2]


class CapturePromptLLM:
    model_version = "rai-audit-llm-v1"

    def __init__(self) -> None:
        self.prompts_seen: list[str] = []
        self.last_usage = {"input_tokens": 280, "output_tokens": 90}

    def complete(self, messages: list[dict[str, str]]) -> str:
        self.prompts_seen.append(json.dumps(messages, ensure_ascii=False))
        return json.dumps(
            {
                "department": "JAL_NIGAM",
                "category": "Water Supply",
                "subcategory": None,
                "district": "Lucknow",
                "block": "Chinhat",
                "summary": "Broken handpump reported in Chinhat, Lucknow.",
                "field_confidence": {
                    "department": 0.94,
                    "category": 0.92,
                    "district": 0.91,
                    "block": 0.87,
                },
            }
        )


def test_end_to_end_synthetic_pii_never_reaches_db_traces_or_llm():
    """Verify synthetic Aadhaar & phone are redacted before DB, LLM prompt, and traces."""
    synthetic_aadhaar = "4321 8765 1098"
    synthetic_phone = "9876501234"
    raw_text = (
        f"Mera naam Suresh Verma, Aadhaar {synthetic_aadhaar}, "
        f"phone {synthetic_phone}, Lucknow Chinhat handpump kharab hai."
    )

    resp = client.post("/grievances/text", json={"text": raw_text, "language": "auto"})
    assert resp.status_code == 201
    gid = resp.json()["grievance_id"]

    llm = CapturePromptLLM()
    session_factory = get_session_factory()
    with session_factory() as session:
        ok = canonicalise_grievance(gid, session, llm_client=llm)
        assert ok is True

        # 1. Prompt sent to LLM must never contain PII
        assert len(llm.prompts_seen) == 1
        for secret in (synthetic_aadhaar, "432187651098", synthetic_phone, "Suresh Verma"):
            assert secret not in llm.prompts_seen[0]
        assert "[AADHAAR_REDACTED]" in llm.prompts_seen[0]
        assert "[PHONE_REDACTED]" in llm.prompts_seen[0]

        # 2. DB row & audit_log & traces must never contain raw PII
        g = session.get(Grievance, gid)
        assert g is not None
        assert synthetic_aadhaar not in g.raw_text_redacted
        assert synthetic_phone not in g.raw_text_redacted

        audits = session.query(AuditLog).filter(AuditLog.grievance_id == gid).all()
        for entry in audits:
            assert synthetic_aadhaar not in entry.reason
            assert synthetic_phone not in entry.reason

        traces = session.query(AICallTrace).filter(AICallTrace.grievance_id == gid).all()
        assert len(traces) >= 1
        for tr in traces:
            if tr.error_summary:
                assert synthetic_phone not in tr.error_summary


def test_no_auto_closure_code_path_exists():
    """Confirm no backend service/API automatically sets status to closed."""
    backend_app = REPO_ROOT / "backend" / "app"
    hits: list[str] = []
    for py_file in backend_app.rglob("*.py"):
        content = py_file.read_text(encoding="utf-8")
        for idx, line in enumerate(content.splitlines(), start=1):
            if "GrievanceStatusEnum.closed" in line or 'status="closed"' in line or "status = 'closed'" in line:
                # Allowed only in enum definition or != closed analytics exclusion filter
                if "class GrievanceStatusEnum" in content and "closed = \"closed\"" in line:
                    continue
                if "!= GrievanceStatusEnum.closed" in line:
                    continue
                hits.append(f"{py_file.name}:{idx}: {line.strip()}")
    assert hits == [], f"Unexpected auto-closure paths found: {hits}"


def test_no_secrets_in_frontend_and_no_real_pii_in_seed_or_eval():
    """Confirm zero API keys in frontend source and zero unredacted real PII in gold set."""
    frontend_src = REPO_ROOT / "frontend" / "src"
    forbidden_tokens = (
        "LLM_API_KEY",
        "ASR_API_KEY",
        "VISION_API_KEY",
        "LANGFUSE_SECRET_KEY",
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
    )
    for ts_file in frontend_src.rglob("*"):
        if ts_file.is_file():
            text = ts_file.read_text(encoding="utf-8")
            for tok in forbidden_tokens:
                assert tok not in text, f"Secret token {tok} found in {ts_file}"

    gold_path = REPO_ROOT / "eval" / "gold_set.jsonl"
    aadhaar_re = re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b")
    phone_re = re.compile(r"(?:\+91[\s-]?|0)?[6-9]\d{9}\b")
    for line in gold_path.read_text(encoding="utf-8").splitlines():
        assert not aadhaar_re.search(line), f"Unexpected 12-digit pattern in gold set: {line}"
        assert not phone_re.search(line), f"Unexpected 10-digit mobile in gold set: {line}"
