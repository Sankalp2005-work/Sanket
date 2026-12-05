"""Phase 12 voice intake transcription confidence field

Revision ID: 0003_phase12_voice_fields
Revises: 0002_phase9_dedup_vectors
Create Date: 2026-12-05
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0003_phase12_voice_fields"
down_revision: Union[str, None] = "0002_phase9_dedup_vectors"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "grievances",
        sa.Column("transcription_confidence", sa.Float(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("grievances", "transcription_confidence")
