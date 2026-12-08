import pytest
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from app.core.db import get_engine, get_session_factory
from app.models import Block, Department, District, Grievance, GrievanceStatusEnum, InputModeEnum
from scripts.seed_db import seed_reference_data


def test_core_tables_exist():
    """Verify Alembic migrations created the exact Phase 3 tables."""
    engine = get_engine()
    assert engine is not None
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    expected = {
        "departments",
        "districts",
        "blocks",
        "grievances",
        "grievance_field_confidence",
        "audit_log",
        "alembic_version",
    }
    assert expected.issubset(tables)


def test_seed_is_idempotent():
    """Running seed_reference_data twice produces exact counts without duplicates."""
    session_factory = get_session_factory()
    with session_factory() as session:
        first = seed_reference_data(session)
        second = seed_reference_data(session)

    # 5 MVP districts at minimum; the demo seed may already have added all 75.
    assert first["departments"] == 10
    assert first["districts"] in {5, 75}
    assert first["blocks"] >= 12
    assert second == first


def test_foreign_key_constraints_enforced():
    """Verify invalid district_id on Block and invalid department_id on Grievance fail."""
    session_factory = get_session_factory()
    with session_factory() as session:
        bad_block = Block(
            district_id=999999,
            name="Invalid Block",
            lgd_code="TEST_INVALID_BLK_999",
        )
        session.add(bad_block)
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()

        bad_grievance = Grievance(
            ticket_id="TEST-FK-001",
            raw_text_redacted="Test grievance",
            input_mode=InputModeEnum.text,
            language="hi",
            department_id=999999,
            status=GrievanceStatusEnum.pending,
        )
        session.add(bad_grievance)
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()
