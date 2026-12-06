from fastapi.testclient import TestClient

from app.core.db import get_session_factory
from app.main import app
from app.models import AuditLog, Grievance
from app.services.pii_redactor import redact

client = TestClient(app)


def test_aadhaar_redaction_formats():
    """Aadhaar numbers with spaces, hyphens, or continuous digits are redacted; all-zero is ignored."""
    text = "Mera Aadhaar 1234 5678 9012 aur 9876-5432-1098 aur 234567890123 hai. Dummy 0000 0000 0000."
    result = redact(text)
    assert "1234 5678 9012" not in result.redacted_text
    assert "9876-5432-1098" not in result.redacted_text
    assert "234567890123" not in result.redacted_text
    assert "0000 0000 0000" in result.redacted_text
    assert result.counts_by_type.get("aadhaar") == 3
    assert all(e.entity_type == "aadhaar" for e in result.detected_entities)


def test_indian_phone_redaction_formats_and_pincode_safe():
    """Indian mobile numbers are redacted while 6-digit pincodes and 1076 stay intact."""
    text = "Call +91 9876543210 or 09123456789 or 87654-32109. Pincode 226001 helpline 1076."
    result = redact(text)
    assert "9876543210" not in result.redacted_text
    assert "09123456789" not in result.redacted_text
    assert "87654-32109" not in result.redacted_text
    assert "226001" in result.redacted_text
    assert "1076" in result.redacted_text
    assert result.counts_by_type.get("phone") == 3


def test_hindi_and_english_name_redaction():
    """Common Hindi and English names are redacted with [NAME_REDACTED]."""
    hi_text = "मेरा नाम रमेश कुमार है और वार्ड 12 में पानी नहीं आ रहा।"
    hi_res = redact(hi_text)
    assert "रमेश" not in hi_res.redacted_text
    assert "[NAME_REDACTED]" in hi_res.redacted_text
    assert "वार्ड 12" in hi_res.redacted_text

    en_text = "Complaint submitted by Suresh Verma regarding broken road in Lucknow."
    en_res = redact(en_text)
    assert "Suresh Verma" not in en_res.redacted_text
    assert "[NAME_REDACTED]" in en_res.redacted_text
    assert "Lucknow" in en_res.redacted_text


def test_clean_text_passes_unchanged():
    """Clean complaint text without PII is not altered (no false-positive placeholders)."""
    clean = "वार्ड 12 का हैंडपंप 3 महीने से खराब है, कृपया ठीक कराएं।"
    result = redact(clean)
    assert result.redacted_text == clean
    assert result.detected_entities == []
    assert result.counts_by_type == {}


def test_redaction_runs_before_db_storage_and_logs_audit():
    """POST /grievances/text stores redacted text in DB and records pii_redacted audit entry."""
    raw_input = "My name is Rajesh Kumar, phone 9876543210, Aadhaar 1234 5678 9012, Ward 12 water issue."
    response = client.post("/grievances/text", json={"text": raw_input, "language": "en"})
    assert response.status_code == 201
    grievance_id = response.json()["grievance_id"]

    session_factory = get_session_factory()
    with session_factory() as session:
        row = session.get(Grievance, grievance_id)
        assert row is not None
        assert "Rajesh Kumar" not in row.raw_text_redacted
        assert "9876543210" not in row.raw_text_redacted
        assert "1234 5678 9012" not in row.raw_text_redacted
        assert "[NAME_REDACTED]" in row.raw_text_redacted
        assert "[PHONE_REDACTED]" in row.raw_text_redacted
        assert "[AADHAAR_REDACTED]" in row.raw_text_redacted

        audits = (
            session.query(AuditLog)
            .filter(AuditLog.grievance_id == grievance_id)
            .all()
        )
        actions = {a.action: a for a in audits}
        assert "created" in actions
        assert "pii_redacted" in actions
        assert "9876543210" not in actions["pii_redacted"].reason
        assert "aadhaar=1" in actions["pii_redacted"].reason
        assert "phone=1" in actions["pii_redacted"].reason
        assert "name=1" in actions["pii_redacted"].reason


def test_redacts_pan_email_voter_id_and_bank_account() -> None:
    text = (
        "My PAN is ABCDE1234F, email citizen.up@example.in, "
        "Voter ID UPR1234567, A/c no 123456789012, IFSC SBIN0001234."
    )
    res = redact(text)
    assert "[PAN_REDACTED]" in res.redacted_text
    assert "[EMAIL_REDACTED]" in res.redacted_text
    assert "[VOTER_ID_REDACTED]" in res.redacted_text
    assert res.redacted_text.count("[BANK_ACCOUNT_REDACTED]") == 2
    assert "ABCDE1234F" not in res.redacted_text
    assert "citizen.up@example.in" not in res.redacted_text
    assert "UPR1234567" not in res.redacted_text
    assert "123456789012" not in res.redacted_text
    assert "SBIN0001234" not in res.redacted_text
