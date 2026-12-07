"""Sentinel / dual-key evaluation metrics (calibration, risk-coverage, engine mix)

Revision ID: 0007_sentinel_eval_metrics
Revises: 0006_phase15_16_eval_and_traces
Create Date: 2026-12-07
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0007_sentinel_eval_metrics"
down_revision: Union[str, None] = "0006_phase15_16_eval_and_traces"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("eval_runs", sa.Column("extra_metrics", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("eval_runs", "extra_metrics")
