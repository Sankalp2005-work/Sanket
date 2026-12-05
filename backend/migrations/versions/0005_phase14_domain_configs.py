"""Phase 14 zero-code domain adapter configs and grievance domain tracking

Revision ID: 0005_phase14_domain_configs
Revises: 0004_phase13_image_fields
Create Date: 2026-12-05
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0005_phase14_domain_configs"
down_revision: Union[str, None] = "0004_phase13_image_fields"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "domain_configs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("domain_name", sa.String(length=64), nullable=False),
        sa.Column("display_name", sa.String(length=200), nullable=False),
        sa.Column("yaml_content", sa.Text(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("activated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("domain_name"),
    )
    op.create_index("ix_domain_configs_is_active", "domain_configs", ["is_active"], unique=False)

    op.add_column(
        "grievances",
        sa.Column("domain", sa.String(length=64), nullable=False, server_default="jansunwai_1076"),
    )
    op.create_index("ix_grievances_domain", "grievances", ["domain"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_grievances_domain", table_name="grievances")
    op.drop_column("grievances", "domain")
    op.drop_index("ix_domain_configs_is_active", table_name="domain_configs")
    op.drop_table("domain_configs")
