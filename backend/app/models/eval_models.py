from datetime import datetime
from typing import Any, Optional
from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class EvalGoldCase(Base):
    __tablename__ = "eval_gold_cases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    case_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    raw_input: Mapped[str] = mapped_column(Text, nullable=False)
    input_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="text")
    language: Mapped[str] = mapped_column(String(32), nullable=False)
    expected_department: Mapped[str] = mapped_column(String(64), nullable=False)
    expected_urgency: Mapped[int] = mapped_column(Integer, nullable=False)
    expected_district: Mapped[str] = mapped_column(String(120), nullable=False)
    is_duplicate: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    duplicate_of: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    is_edge_case: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    edge_case_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class EvalRun(Base):
    __tablename__ = "eval_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    gold_set_size: Mapped[int] = mapped_column(Integer, nullable=False)
    gold_set_provenance: Mapped[str] = mapped_column(String(160), nullable=False)
    top1_accuracy: Mapped[float] = mapped_column(Float, nullable=False)
    top3_accuracy: Mapped[float] = mapped_column(Float, nullable=False)
    coverage_at_precision: Mapped[float] = mapped_column(Float, nullable=False)
    configured_threshold_coverage: Mapped[float] = mapped_column(Float, nullable=False)
    configured_threshold_precision: Mapped[float] = mapped_column(Float, nullable=False)
    urgency_mae: Mapped[float] = mapped_column(Float, nullable=False)
    cluster_purity: Mapped[float] = mapped_column(Float, nullable=False)
    p95_latency_ms: Mapped[float] = mapped_column(Float, nullable=False)
    cost_per_1000: Mapped[float] = mapped_column(Float, nullable=False)
    baseline_metrics: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    by_language: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    by_district: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # Calibration (ECE + reliability bins), risk-coverage curve, Sentinel-only and
    # dual-key statistics, engine mix. Nullable for runs recorded before migration 0007.
    extra_metrics: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)


class AICallTrace(Base):
    __tablename__ = "ai_call_traces"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    grievance_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("grievances.id", ondelete="SET NULL"), nullable=True
    )
    call_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    model_version: Mapped[str] = mapped_column(String(120), nullable=False)
    input_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    latency_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    cost_inr: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    success: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    error_summary: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    langfuse_trace_id: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
