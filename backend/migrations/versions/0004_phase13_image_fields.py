"""Phase 13 image intake evidence tags and tag confidence fields

Revision ID: 0004_phase13_image_fields
Revises: 0003_phase12_voice_fields
Create Date: 2026-12-05
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0004_phase13_image_fields"
down_revision: Union[str, None] = "0003_phase12_voice_fields"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "grievances",
        sa.Column("evidence_tags", sa.JSON(), nullable=True),
    )
    op.add_column(
        "grievances",
        sa.Column("tag_confidence", sa.Float(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("grievances", "tag_confidence")
    op.drop_column("grievances", "evidence_tags")
