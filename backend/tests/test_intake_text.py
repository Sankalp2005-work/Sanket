from fastapi.testclient import TestClient

from app.core.db import get_session_factory
from app.main import app
from app.models import AuditLog

client = TestClient(app)


def test_submit_hindi_text_creates_grievance_and_audit_log():
    """Valid Hindi submission persists grievance (pending) + created audit log."""
    hindi_text = "वार्ड 12 का हैंडपंप 3 महीने से खराब है, कृपया ठीक कराएं।"
    response = client.post(
        "/grievances/text",
        json={"text": hindi_text, "language": "auto"},
    )
    assert response.status_code == 201
    data = response.json()

    assert data["ticket_id"].startswith("SANKET-2026-")
    assert data["status"] == "pending"
    assert data["detected_language"] == "hi"
    grievance_id = data["grievance_id"]

    # Verify GET /grievances/{id}
    get_resp = client.get(f"/grievances/{grievance_id}")
    assert get_resp.status_code == 200
    detail = get_resp.json()
    assert detail["ticket_id"] == data["ticket_id"]
    assert detail["raw_text_redacted"] == hindi_text
    assert detail["input_mode"] == "text"
    assert detail["language"] == "hi"
    assert detail["status"] in {"pending", "abstained"}
    # Without an LLM key the offline Sentinel pre-fills its suggestion for the reviewer.
    assert detail["department_id"] is None or detail["department_code"] == "JAL_NIGAM"

    # Verify matching AuditLog entry
    session_factory = get_session_factory()
    with session_factory() as session:
        audit = (
            session.query(AuditLog)
            .filter(AuditLog.grievance_id == grievance_id, AuditLog.action == "created")
            .order_by(AuditLog.id.asc())
            .first()
        )
        assert audit is not None
        assert audit.action == "created"
        assert audit.actor == "citizen"


def test_empty_text_rejected_with_422():
    """Empty or whitespace-only text returns HTTP 422."""
    resp_empty = client.post("/grievances/text", json={"text": ""})
    assert resp_empty.status_code == 422

    resp_ws = client.post("/grievances/text", json={"text": "   \n\t  "})
    assert resp_ws.status_code == 422


def test_over_length_text_rejected_with_422():
    """Text exceeding 5000 characters returns HTTP 422."""
    long_text = "a" * 5001
    response = client.post("/grievances/text", json={"text": long_text})
    assert response.status_code == 422


def test_get_nonexistent_grievance_returns_404():
    """GET /grievances/{id} for unknown ID returns HTTP 404."""
    response = client.get("/grievances/99999999")
    assert response.status_code == 404
