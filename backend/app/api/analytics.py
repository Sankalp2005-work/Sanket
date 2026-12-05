from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.services.analytics_service import (
    CategoryTrendItem,
    DepartmentBacklogItem,
    HeatmapResponse,
    get_category_trends,
    get_department_backlog,
    get_district_heatmap,
)
from app.services.briefing_generator import BriefingResponse, generate_hindi_briefing
from app.services.cost_meter import (
    CostMeterResponse,
    SystemHealthMetricsResponse,
    get_cost_meter,
    get_system_health_metrics,
)
from app.services.spike_detector import SpikeAlertItem, detect_spikes

router = APIRouter(tags=["analytics"])


@router.get("/districts/heatmap", response_model=HeatmapResponse)
def district_heatmap(db: Session = Depends(get_db)) -> HeatmapResponse:
    """Return complaint counts per seeded UP district plus offline GeoJSON."""
    return get_district_heatmap(db)


@router.get("/analytics/trends", response_model=list[CategoryTrendItem])
def analytics_trends(
    days: int = Query(default=7, ge=1, le=90),
    limit: int = Query(default=5, ge=1, le=20),
    db: Session = Depends(get_db),
) -> list[CategoryTrendItem]:
    """Return top N complaint categories over the trailing window."""
    return get_category_trends(db, days=days, limit=limit)


@router.get("/analytics/backlog", response_model=list[DepartmentBacklogItem])
def analytics_backlog(
    db: Session = Depends(get_db),
) -> list[DepartmentBacklogItem]:
    """Return non-closed grievance backlog counts per department."""
    return get_department_backlog(db)


@router.get("/analytics/spikes", response_model=list[SpikeAlertItem])
def analytics_spikes(db: Session = Depends(get_db)) -> list[SpikeAlertItem]:
    """Return computed district + category spikes exceeding configurable threshold."""
    return detect_spikes(db)


@router.get("/analytics/briefing", response_model=BriefingResponse)
def analytics_briefing(
    days: int = Query(default=7, ge=1, le=30),
    db: Session = Depends(get_db),
) -> BriefingResponse:
    """Generate a Hindi daily briefing grounded strictly in Phase 10 analytics."""
    return generate_hindi_briefing(db, days=days)


@router.get("/analytics/cost-meter", response_model=CostMeterResponse)
def analytics_cost_meter(
    window_hours: int = Query(default=24, ge=1, le=720),
    db: Session = Depends(get_db),
) -> CostMeterResponse:
    """Return live traced spend, processed complaints, and cost-per-1000 INR."""
    return get_cost_meter(db, window_hours=window_hours)


@router.get("/analytics/system-health", response_model=SystemHealthMetricsResponse)
def analytics_system_health(
    window_hours: int = Query(default=24, ge=1, le=720),
    db: Session = Depends(get_db),
) -> SystemHealthMetricsResponse:
    """Return rolling p95/p99 latency and error rate per AI call type from traces."""
    return get_system_health_metrics(db, window_hours=window_hours)
