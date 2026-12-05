"""Phase 9 duplicate detection tables with pgvector embeddings

Revision ID: 0002_phase9_dedup_vectors
Revises: 0001_phase3_core_schema
Create Date: 2026-12-05
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector


revision: str = "0002_phase9_dedup_vectors"
down_revision: Union[str, None] = "0001_phase3_core_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector;")

    op.create_index("ix_grievances_created_at", "grievances", ["created_at"], unique=False)

    op.create_table(
        "grievance_embeddings",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("grievance_id", sa.Integer(), nullable=False),
        sa.Column("embedding", Vector(1024), nullable=False),
        sa.Column("model_name", sa.String(length=120), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["grievance_id"], ["grievances.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("grievance_id"),
    )
    op.create_index(
        "ix_grievance_embeddings_grievance_id",
        "grievance_embeddings",
        ["grievance_id"],
        unique=True,
    )

    op.create_table(
        "duplicate_clusters",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("master_grievance_id", sa.Integer(), nullable=False),
        sa.Column("department_id", sa.Integer(), nullable=True),
        sa.Column("district_id", sa.Integer(), nullable=True),
        sa.Column("category", sa.String(length=120), nullable=True),
        sa.Column("member_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("cluster_quality_score", sa.Float(), nullable=False, server_default="1.0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["district_id"], ["districts.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["master_grievance_id"], ["grievances.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_duplicate_clusters_master", "duplicate_clusters", ["master_grievance_id"], unique=False)
    op.create_index("ix_duplicate_clusters_dept_dist", "duplicate_clusters", ["department_id", "district_id"], unique=False)

    op.create_table(
        "duplicate_cluster_members",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("cluster_id", sa.Integer(), nullable=False),
        sa.Column("grievance_id", sa.Integer(), nullable=False),
        sa.Column("similarity_score", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["cluster_id"], ["duplicate_clusters.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["grievance_id"], ["grievances.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("grievance_id"),
    )
    op.create_index("ix_duplicate_cluster_members_cluster_id", "duplicate_cluster_members", ["cluster_id"], unique=False)
    op.create_index("ix_duplicate_cluster_members_grievance_id", "duplicate_cluster_members", ["grievance_id"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_duplicate_cluster_members_grievance_id", table_name="duplicate_cluster_members")
    op.drop_index("ix_duplicate_cluster_members_cluster_id", table_name="duplicate_cluster_members")
    op.drop_table("duplicate_cluster_members")

    op.drop_index("ix_duplicate_clusters_dept_dist", table_name="duplicate_clusters")
    op.drop_index("ix_duplicate_clusters_master", table_name="duplicate_clusters")
    op.drop_table("duplicate_clusters")

    op.drop_index("ix_grievance_embeddings_grievance_id", table_name="grievance_embeddings")
    op.drop_table("grievance_embeddings")

    op.drop_index("ix_grievances_created_at", table_name="grievances")
