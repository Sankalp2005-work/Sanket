"""Phase 15 evaluation tables and Phase 16 AI call traces

Revision ID: 0006_phase15_16_eval_and_traces
Revises: 0005_phase14_domain_configs
Create Date: 2026-12-05
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0006_phase15_16_eval_and_traces"
down_revision: Union[str, None] = "0005_phase14_domain_configs"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "eval_gold_cases",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("case_id", sa.String(length=64), nullable=False),
        sa.Column("raw_input", sa.Text(), nullable=False),
        sa.Column("input_mode", sa.String(length=32), nullable=False),
        sa.Column("language", sa.String(length=32), nullable=False),
        sa.Column("expected_department", sa.String(length=64), nullable=False),
        sa.Column("expected_urgency", sa.Integer(), nullable=False),
        sa.Column("expected_district", sa.String(length=120), nullable=False),
        sa.Column("is_duplicate", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("duplicate_of", sa.String(length=64), nullable=True),
        sa.Column("is_edge_case", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("edge_case_type", sa.String(length=64), nullable=True),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("case_id"),
    )

    op.create_table(
        "eval_runs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("run_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("gold_set_size", sa.Integer(), nullable=False),
        sa.Column("gold_set_provenance", sa.String(length=160), nullable=False),
        sa.Column("top1_accuracy", sa.Float(), nullable=False),
        sa.Column("top3_accuracy", sa.Float(), nullable=False),
        sa.Column("coverage_at_precision", sa.Float(), nullable=False),
        sa.Column("configured_threshold_coverage", sa.Float(), nullable=False),
        sa.Column("configured_threshold_precision", sa.Float(), nullable=False),
        sa.Column("urgency_mae", sa.Float(), nullable=False),
        sa.Column("cluster_purity", sa.Float(), nullable=False),
        sa.Column("p95_latency_ms", sa.Float(), nullable=False),
        sa.Column("cost_per_1000", sa.Float(), nullable=False),
        sa.Column("baseline_metrics", sa.JSON(), nullable=False),
        sa.Column("by_language", sa.JSON(), nullable=False),
        sa.Column("by_district", sa.JSON(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "ai_call_traces",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("grievance_id", sa.Integer(), nullable=True),
        sa.Column("call_type", sa.String(length=64), nullable=False),
        sa.Column("model_version", sa.String(length=120), nullable=False),
        sa.Column("input_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("output_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("latency_ms", sa.Float(), nullable=False, server_default="0"),
        sa.Column("cost_inr", sa.Float(), nullable=False, server_default="0"),
        sa.Column("success", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("error_summary", sa.String(length=300), nullable=True),
        sa.Column("langfuse_trace_id", sa.String(length=120), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["grievance_id"], ["grievances.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_call_traces_call_type", "ai_call_traces", ["call_type"], unique=False)
    op.create_index("ix_ai_call_traces_created_at", "ai_call_traces", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_ai_call_traces_created_at", table_name="ai_call_traces")
    op.drop_index("ix_ai_call_traces_call_type", table_name="ai_call_traces")
    op.drop_table("ai_call_traces")
    op.drop_table("eval_runs")
    op.drop_table("eval_gold_cases")
