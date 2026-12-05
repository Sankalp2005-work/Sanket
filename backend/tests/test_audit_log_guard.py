import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.core.db import get_session_factory
from app.models import AuditLog, Grievance, GrievanceStatusEnum, InputModeEnum


def _create_test_grievance_and_audit(session) -> tuple[Grievance, AuditLog]:
    grievance = Grievance(
        ticket_id="TEST-AUDIT-GUARD-001",
        raw_text_redacted="Sample grievance for audit log immutability test",
        input_mode=InputModeEnum.text,
        language="hi",
        status=GrievanceStatusEnum.pending,
    )
    session.add(grievance)
    session.flush()

    entry = AuditLog(
        grievance_id=grievance.id,
        action="created",
        actor="test_suite",
        reason="Phase 3 audit guard verification",
    )
    session.add(entry)
    session.commit()
    return grievance, entry


def test_audit_log_blocks_orm_and_sql_mutations():
    """Verify both ORM and raw SQL UPDATE/DELETE on audit_log raise an error."""
    session_factory = get_session_factory()
    with session_factory() as session:
        # Clean up any leftover test grievance if no audit entry blocked it;
        # use a unique ticket_id per run or check existing.
        existing = (
            session.query(Grievance)
            .filter(Grievance.ticket_id == "TEST-AUDIT-GUARD-001")
            .first()
        )
        if existing is None:
            _, entry = _create_test_grievance_and_audit(session)
        else:
            entry = (
                session.query(AuditLog)
                .filter(AuditLog.grievance_id == existing.id)
                .first()
            )
            assert entry is not None

        # 1. ORM-level UPDATE must fail
        entry.reason = "Tampered reason"
        with pytest.raises(PermissionError, match="append-only"):
            session.flush()
        session.rollback()

        # 2. ORM-level DELETE must fail
        with pytest.raises(PermissionError, match="append-only"):
            session.delete(entry)
            session.flush()
        session.rollback()

        # 3. Raw SQL UPDATE must fail at PostgreSQL trigger level
        with pytest.raises(DBAPIError, match="append-only"):
            session.execute(
                text("UPDATE audit_log SET reason = 'SQL Tamper' WHERE id = :id"),
                {"id": entry.id},
            )
        session.rollback()

        # 4. Raw SQL DELETE must fail at PostgreSQL trigger level
        with pytest.raises(DBAPIError, match="append-only"):
            session.execute(
                text("DELETE FROM audit_log WHERE id = :id"),
                {"id": entry.id},
            )
        session.rollback()
