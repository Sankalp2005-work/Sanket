import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

from pydantic import BaseModel
from sqlalchemy import case, desc, func, select
from sqlalchemy.orm import Session

from app.models import Department, District, Grievance, GrievanceStatusEnum
from app.services.domain_loader import get_active_domain_runtime

GEOJSON_PATH = Path(__file__).resolve().parents[2] / "assets" / "up_districts.geojson"


class DistrictHeatmapItem(BaseModel):
    district_id: int
    district_name: str
    lgd_code: str
    total_count: int
    auto_routed_count: int
    abstained_count: int
    overridden_count: int
    high_urgency_count: int
    centroid: list[float]


class HeatmapResponse(BaseModel):
    districts: list[DistrictHeatmapItem]
    geojson: dict[str, Any]


class CategoryTrendItem(BaseModel):
    category: str
    count: int
    share_pct: float


class DepartmentBacklogItem(BaseModel):
    department_id: int
    department_code: str
    department_name: str
    open_total: int
    auto_routed_count: int
    abstained_count: int
    overridden_count: int
    pending_count: int
    # Closing-the-loop states: still open until the citizen confirms.
    resolved_count: int = 0  # officer replied, awaiting the citizen
    reopened_count: int = 0  # citizen said it is not fixed


def load_up_districts_geojson() -> dict[str, Any]:
    with GEOJSON_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def get_district_heatmap(db: Session) -> HeatmapResponse:
    """Aggregate grievance counts per seeded district and attach offline UP GeoJSON."""
    geojson = load_up_districts_geojson()
    centroid_by_name: dict[str, list[float]] = {}
    for feat in geojson.get("features", []):
        props = feat.get("properties", {})
        name = str(props.get("name", "")).strip().lower()
        centroid = props.get("centroid")
        if name and isinstance(centroid, list) and len(centroid) == 2:
            centroid_by_name[name] = [float(centroid[0]), float(centroid[1])]

    stmt = (
        select(
            District.id,
            District.name,
            District.lgd_code,
            func.count(Grievance.id).label("total_count"),
            func.coalesce(
                func.sum(
                    case((Grievance.status == GrievanceStatusEnum.auto_routed, 1), else_=0)
                ),
                0,
            ).label("auto_routed_count"),
            func.coalesce(
                func.sum(
                    case((Grievance.status == GrievanceStatusEnum.abstained, 1), else_=0)
                ),
                0,
            ).label("abstained_count"),
            func.coalesce(
                func.sum(
                    case((Grievance.status == GrievanceStatusEnum.overridden, 1), else_=0)
                ),
                0,
            ).label("overridden_count"),
            func.coalesce(
                func.sum(case((Grievance.urgency_score >= 4, 1), else_=0)),
                0,
            ).label("high_urgency_count"),
        )
        .outerjoin(Grievance, Grievance.district_id == District.id)
        .group_by(District.id, District.name, District.lgd_code)
        .order_by(desc(func.count(Grievance.id)), District.name.asc())
    )

    rows = db.execute(stmt).all()
    items: list[DistrictHeatmapItem] = []
    counts_by_name_lower: dict[str, int] = {}
    for row in rows:
        total = int(row.total_count)
        counts_by_name_lower[row.name.strip().lower()] = total
        items.append(
            DistrictHeatmapItem(
                district_id=row.id,
                district_name=row.name,
                lgd_code=row.lgd_code,
                total_count=total,
                auto_routed_count=int(row.auto_routed_count),
                abstained_count=int(row.abstained_count),
                overridden_count=int(row.overridden_count),
                high_urgency_count=int(row.high_urgency_count),
                centroid=centroid_by_name.get(row.name.strip().lower(), [26.85, 80.95]),
            )
        )

    for feat in geojson.get("features", []):
        props = feat.setdefault("properties", {})
        fname = str(props.get("name", "")).strip().lower()
        props["total_count"] = counts_by_name_lower.get(fname, 0)

    return HeatmapResponse(districts=items, geojson=geojson)


def get_category_trends(
    db: Session,
    days: int = 7,
    limit: int = 5,
) -> list[CategoryTrendItem]:
    """Return top N complaint categories over the trailing `days` window."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    rows = db.execute(
        select(
            Grievance.category.label("category"),
            func.count(Grievance.id).label("cnt"),
        )
        .where(Grievance.created_at >= cutoff)
        .group_by(Grievance.category)
        .order_by(desc(func.count(Grievance.id)))
        .limit(limit)
    ).all()

    total_window = db.execute(
        select(func.count(Grievance.id)).where(Grievance.created_at >= cutoff)
    ).scalar_one()
    denom = max(1, int(total_window))

    return [
        CategoryTrendItem(
            category=row.category or "Uncategorised",
            count=int(row.cnt),
            share_pct=round((int(row.cnt) / denom) * 100.0, 1),
        )
        for row in rows
    ]


def get_department_backlog(
    db: Session,
    domain: Optional[str] = None,
) -> list[DepartmentBacklogItem]:
    """Return per-department open (non-closed) grievance counts for the active domain."""
    if domain is None:
        active = get_active_domain_runtime(db)
        domain = active.domain_name if active is not None else "jansunwai_1076"
    stmt = (
        select(
            Department.id,
            Department.code,
            Department.name,
            func.coalesce(
                func.sum(
                    case((Grievance.status != GrievanceStatusEnum.closed, 1), else_=0)
                ),
                0,
            ).label("open_total"),
            func.coalesce(
                func.sum(
                    case((Grievance.status == GrievanceStatusEnum.auto_routed, 1), else_=0)
                ),
                0,
            ).label("auto_routed_count"),
            func.coalesce(
                func.sum(
                    case((Grievance.status == GrievanceStatusEnum.abstained, 1), else_=0)
                ),
                0,
            ).label("abstained_count"),
            func.coalesce(
                func.sum(
                    case((Grievance.status == GrievanceStatusEnum.overridden, 1), else_=0)
                ),
                0,
            ).label("overridden_count"),
            func.coalesce(
                func.sum(
                    case((Grievance.status == GrievanceStatusEnum.pending, 1), else_=0)
                ),
                0,
            ).label("pending_count"),
            _status_count(GrievanceStatusEnum.resolved).label("resolved_count"),
            _status_count(GrievanceStatusEnum.reopened).label("reopened_count"),
        )
        .outerjoin(Grievance, Grievance.department_id == Department.id)
        .where(Department.domain == domain)
        .group_by(Department.id, Department.code, Department.name)
        .order_by(desc("open_total"), Department.name.asc())
    )

    rows = db.execute(stmt).all()
    return [
        DepartmentBacklogItem(
            department_id=row.id,
            department_code=row.code,
            department_name=row.name,
            open_total=int(row.open_total),
            auto_routed_count=int(row.auto_routed_count),
            abstained_count=int(row.abstained_count),
            overridden_count=int(row.overridden_count),
            pending_count=int(row.pending_count),
            resolved_count=int(row.resolved_count),
            reopened_count=int(row.reopened_count),
        )
        for row in rows
    ]


def _status_count(status: GrievanceStatusEnum):
    return func.coalesce(func.sum(case((Grievance.status == status, 1), else_=0)), 0)
