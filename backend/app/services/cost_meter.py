from datetime import datetime, timedelta, timezone
from typing import Optional

import numpy as np
from pydantic import BaseModel
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models import AICallTrace, Grievance, GrievanceStatusEnum


class CostMeterResponse(BaseModel):
    window_hours: int
    total_spend_inr: float
    total_ai_calls: int
    complaints_processed: int
    auto_routed_count: int
    abstained_count: int
    overridden_count: int
    cost_per_1000_inr: float


class CallTypeHealthItem(BaseModel):
    call_type: str
    call_count: int
    error_count: int
    error_rate: float
    p95_latency_ms: float
    p99_latency_ms: float


class SystemHealthMetricsResponse(BaseModel):
    window_hours: int
    total_calls: int
    overall_error_rate: float
    per_call_type: list[CallTypeHealthItem]


def get_cost_meter(db: Session, window_hours: int = 24) -> CostMeterResponse:
    """Aggregate live traced AI spend and complaint counts over a rolling window."""
    cutoff = datetime.now(timezone.utc) - timedelta(hours=window_hours)

    trace_row = db.execute(
        select(
            func.coalesce(func.sum(AICallTrace.cost_inr), 0.0).label("spend"),
            func.count(AICallTrace.id).label("calls"),
        ).where(AICallTrace.created_at >= cutoff)
    ).one()

    g_row = db.execute(
        select(
            func.count(Grievance.id).label("processed"),
            func.coalesce(
                func.sum(case((Grievance.status == GrievanceStatusEnum.auto_routed, 1), else_=0)),
                0,
            ).label("auto_routed"),
            func.coalesce(
                func.sum(case((Grievance.status == GrievanceStatusEnum.abstained, 1), else_=0)),
                0,
            ).label("abstained"),
            func.coalesce(
                func.sum(case((Grievance.status == GrievanceStatusEnum.overridden, 1), else_=0)),
                0,
            ).label("overridden"),
        ).where(Grievance.created_at >= cutoff)
    ).one()

    total_spend = float(trace_row.spend or 0.0)
    total_calls = int(trace_row.calls or 0)
    processed = int(g_row.processed or 0)
    auto_routed = int(g_row.auto_routed or 0)
    abstained = int(g_row.abstained or 0)
    overridden = int(g_row.overridden or 0)

    denom = processed if processed > 0 else total_calls
    cost_per_1000 = round((total_spend / denom) * 1000.0, 2) if denom > 0 else 0.0

    return CostMeterResponse(
        window_hours=window_hours,
        total_spend_inr=round(total_spend, 4),
        total_ai_calls=total_calls,
        complaints_processed=processed,
        auto_routed_count=auto_routed,
        abstained_count=abstained,
        overridden_count=overridden,
        cost_per_1000_inr=cost_per_1000,
    )


def get_system_health_metrics(
    db: Session, window_hours: int = 24
) -> SystemHealthMetricsResponse:
    """Compute p95/p99 latency and error rate per AI call type from real traces."""
    cutoff = datetime.now(timezone.utc) - timedelta(hours=window_hours)
    rows = db.execute(
        select(AICallTrace).where(AICallTrace.created_at >= cutoff)
    ).scalars().all()

    grouped: dict[str, list[AICallTrace]] = {}
    for r in rows:
        grouped.setdefault(r.call_type, []).append(r)

    items: list[CallTypeHealthItem] = []
    total_errors = 0
    for ctype, entries in sorted(grouped.items()):
        latencies = [float(e.latency_ms) for e in entries]
        err_cnt = sum(1 for e in entries if not e.success)
        total_errors += err_cnt
        p95 = float(np.percentile(latencies, 95)) if latencies else 0.0
        p99 = float(np.percentile(latencies, 99)) if latencies else 0.0
        items.append(
            CallTypeHealthItem(
                call_type=ctype,
                call_count=len(entries),
                error_count=err_cnt,
                error_rate=round(err_cnt / len(entries), 4),
                p95_latency_ms=round(p95, 2),
                p99_latency_ms=round(p99, 2),
            )
        )

    total_calls = len(rows)
    return SystemHealthMetricsResponse(
        window_hours=window_hours,
        total_calls=total_calls,
        overall_error_rate=round(total_errors / total_calls, 4) if total_calls else 0.0,
        per_call_type=items,
    )
