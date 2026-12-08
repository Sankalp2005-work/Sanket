"""Persist consented filing callbacks and keypad acknowledgements."""

import sqlalchemy as sa
from alembic import op

revision = "0010_intake_callback"
down_revision = "0009_citizen_contacts_otp"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "intake_callbacks",
        sa.Column("grievance_id", sa.Integer(), sa.ForeignKey("grievances.id", ondelete="RESTRICT"), primary_key=True),
        sa.Column("contact_id", sa.Integer(), sa.ForeignKey("citizen_contacts.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("state", sa.String(24), nullable=False),
        sa.Column("call_sid", sa.String(34), unique=True, nullable=True),
        sa.Column("requested_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("dispatched_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_intake_callbacks_contact_id", "intake_callbacks", ["contact_id"])
    op.create_index("ix_intake_callbacks_state", "intake_callbacks", ["state"])


def downgrade() -> None:
    op.drop_table("intake_callbacks")
