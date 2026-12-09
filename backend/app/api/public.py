"""Public numbers for the home page: counts only, no complaint text, no names, no places below
district level.

``GET /public/stats`` is cached in memory for ``PUBLIC_STATS_TTL`` seconds, so home-page visits
do not keep a scale-to-zero database (Neon) awake.
"""

import threading
import time
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models.grievance import Grievance, GrievanceStatusEnum

router = APIRouter(prefix="/public", tags=["public"])

PUBLIC_STATS_TTL = 300.0
_cache: dict[str, object] = {}
_lock = threading.Lock()


def _count(condition):
    return func.coalesce(func.sum(case((condition, 1), else_=0)), 0)


def compute_stats(db: Session, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    since = now - timedelta(days=30)
    row = db.execute(
        select(
            func.count(Grievance.id).label("total"),
            _count(Grievance.created_at >= since).label("last_30_days"),
            _count(Grievance.status == GrievanceStatusEnum.closed).label("closed"),
            _count(Grievance.status == GrievanceStatusEnum.resolved).label("awaiting_confirmation"),
            _count(Grievance.status == GrievanceStatusEnum.reopened).label("reopened"),
            _count(Grievance.status.in_([GrievanceStatusEnum.auto_routed, GrievanceStatusEnum.overridden,
                                          GrievanceStatusEnum.closed, GrievanceStatusEnum.resolved,
                                          GrievanceStatusEnum.reopened])).label("routed"),
            func.count(func.distinct(Grievance.district_id)).label("districts"),
            func.count(func.distinct(Grievance.department_id)).label("departments"),
        )
    ).one()
    total = int(row.total)
    routed = int(row.routed)
    return {
        "total": total,
        "last_30_days": int(row.last_30_days),
        "closed_with_citizen_confirmation": int(row.closed),
        "awaiting_citizen_confirmation": int(row.awaiting_confirmation),
        "reopened_by_citizen": int(row.reopened),
        "routed_share": round(routed / total, 3) if total else 0.0,
        "districts": int(row.districts),
        "departments": int(row.departments),
        "as_of": now.isoformat(timespec="seconds"),
    }


@router.get("/stats")
def public_stats(db: Session = Depends(get_db)) -> dict:
    with _lock:
        cached = _cache.get("stats")
        if cached and time.monotonic() - float(_cache["at"]) < PUBLIC_STATS_TTL:  # type: ignore[arg-type]
            return cached  # type: ignore[return-value]
    stats = compute_stats(db)
    with _lock:
        _cache["stats"], _cache["at"] = stats, time.monotonic()
    return stats


def reset_cache() -> None:
    with _lock:
        _cache.clear()
