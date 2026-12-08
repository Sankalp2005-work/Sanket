"""Closing the loop: officer resolutions, integrity check, citizen confirmation

Adds the ``resolved`` (awaiting citizen confirmation) and ``reopened`` grievance statuses
and the ``grievance_resolutions`` table.

Revision ID: 0008_resolution_loop
Revises: 0007_sentinel_eval_metrics
Create Date: 2026-12-07
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0008_resolution_loop"
down_revision: Union[str, None] = "0007_sentinel_eval_metrics"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # New enum values must be committed before any statement can use them.
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE grievance_status_enum ADD VALUE IF NOT EXISTS 'resolved'")
        op.execute("ALTER TYPE grievance_status_enum ADD VALUE IF NOT EXISTS 'reopened'")

    op.create_table(
        "grievance_resolutions",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "grievance_id",
            sa.Integer(),
            sa.ForeignKey("grievances.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("officer_id", sa.String(length=120), nullable=False),
        sa.Column("note_redacted", sa.Text(), nullable=False),
        sa.Column("integrity_score", sa.Integer(), nullable=False),
        sa.Column("integrity_verdict", sa.String(length=32), nullable=False),
        sa.Column("integrity_flags", sa.JSON(), nullable=False),
        sa.Column("integrity_version", sa.String(length=64), nullable=False),
        sa.Column("flags_acknowledged", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("citizen_satisfied", sa.Boolean(), nullable=True),
        sa.Column("feedback_reason", sa.String(length=64), nullable=True),
        sa.Column("feedback_comment_redacted", sa.Text(), nullable=True),
        sa.Column("feedback_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index(
        "ix_grievance_resolutions_grievance_id", "grievance_resolutions", ["grievance_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_grievance_resolutions_grievance_id", table_name="grievance_resolutions")
    op.drop_table("grievance_resolutions")
    # PostgreSQL cannot drop enum values; rows using them are moved back to a known state.
    op.execute(
        "UPDATE grievances SET status = 'overridden' WHERE status IN ('resolved', 'reopened')"
    )
