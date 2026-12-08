import ast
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


_CLOSER = "_close_on_citizen_confirmation"
_CLOSER_CALLER = "apply_citizen_feedback"


def _assigns_closed(node: ast.AST) -> bool:
    """True for `x.status = GrievanceStatusEnum.closed` / `= "closed"` (any target)."""
    if isinstance(node, (ast.Assign, ast.AnnAssign)):
        value = node.value
    elif isinstance(node, ast.keyword) and node.arg == "status":
        value = node.value
    else:
        return False
    if isinstance(value, ast.Attribute) and value.attr == "closed":
        return isinstance(value.value, ast.Name) and value.value.id == "GrievanceStatusEnum"
    return isinstance(value, ast.Constant) and value.value == "closed" and not isinstance(node, ast.AnnAssign)


def test_no_auto_closure_code_path_exists():
    """SANKET never closes a complaint by itself: only the citizen's explicit confirmation can.

    Checked on the syntax tree, not by text search:
    1. Every assignment of the closed status in backend/app sits inside one function,
       `_close_on_citizen_confirmation` (the enum definition itself is the only exception).
    2. That function is called from exactly one place: the citizen-feedback function shared
       by the web page and WhatsApp (both need the citizen's own yes).
    """
    backend_app = REPO_ROOT / "backend" / "app"
    offenders: list[str] = []
    callers: list[str] = []
    for py_file in backend_app.rglob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for func in [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]:
            for node in ast.walk(func):
                if _assigns_closed(node) and func.name != _CLOSER:
                    offenders.append(f"{py_file.name}:{node.lineno} in {func.name}()")
                if isinstance(node, ast.Call) and getattr(node.func, "id", None) == _CLOSER:
                    callers.append(f"{py_file.name}:{func.name}")
        # Module-level and class-level assignments outside any function (except the enum member).
        for node in tree.body:
            if isinstance(node, ast.ClassDef) and node.name == "GrievanceStatusEnum":
                continue
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for sub in ast.walk(node):
                    if _assigns_closed(sub):
                        offenders.append(f"{py_file.name}:{sub.lineno} (module level)")
    assert offenders == [], f"Complaint-closing code outside the citizen path: {offenders}"
    assert callers == [f"resolution.py:{_CLOSER_CALLER}"], f"Unexpected callers of {_CLOSER}: {callers}"


def test_closure_requires_ticket_awaiting_citizen():
    """Even the sanctioned path refuses to close a ticket that was never reported resolved."""
    import pytest

    from app.api.resolution import _close_on_citizen_confirmation
    from app.models import GrievanceStatusEnum

    for state in ("pending", "auto_routed", "abstained", "overridden", "reopened"):
        g = Grievance(status=GrievanceStatusEnum(state))
        with pytest.raises(ValueError):
            _close_on_citizen_confirmation(g)
        assert g.status == GrievanceStatusEnum(state)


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
