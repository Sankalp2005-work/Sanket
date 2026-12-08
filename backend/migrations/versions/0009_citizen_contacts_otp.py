"""Citizen channels: encrypted contact numbers (WhatsApp updates) and OTP challenges

Revision ID: 0009_citizen_contacts_otp
Revises: 0008_resolution_loop
Create Date: 2026-12-08
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0009_citizen_contacts_otp"
down_revision: Union[str, None] = "0008_resolution_loop"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "citizen_contacts",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("grievance_id", sa.Integer(), sa.ForeignKey("grievances.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("phone_hash", sa.String(length=64), nullable=False),
        sa.Column("phone_encrypted", sa.Text(), nullable=False),
        sa.Column("phone_masked", sa.String(length=32), nullable=False),
        sa.Column("channel", sa.String(length=16), nullable=False, server_default="whatsapp"),
        sa.Column("verified", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("updates_opt_in", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("consent_version", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("opted_out_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("grievance_id", "phone_hash", name="uq_contact_grievance_phone"),
    )
    op.create_index("ix_citizen_contacts_grievance_id", "citizen_contacts", ["grievance_id"])
    op.create_index("ix_citizen_contacts_phone_hash", "citizen_contacts", ["phone_hash"])

    op.create_table(
        "otp_challenges",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("grievance_id", sa.Integer(), sa.ForeignKey("grievances.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("phone_hash", sa.String(length=64), nullable=False),
        sa.Column("code_hash", sa.String(length=64), nullable=False),
        sa.Column("purpose", sa.String(length=32), nullable=False, server_default="citizen_action"),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_otp_challenges_grievance_id", "otp_challenges", ["grievance_id"])
    op.create_index("ix_otp_challenges_phone_hash", "otp_challenges", ["phone_hash"])


def downgrade() -> None:
    op.drop_index("ix_otp_challenges_phone_hash", table_name="otp_challenges")
    op.drop_index("ix_otp_challenges_grievance_id", table_name="otp_challenges")
    op.drop_table("otp_challenges")
    op.drop_index("ix_citizen_contacts_phone_hash", table_name="citizen_contacts")
    op.drop_index("ix_citizen_contacts_grievance_id", table_name="citizen_contacts")
    op.drop_table("citizen_contacts")
