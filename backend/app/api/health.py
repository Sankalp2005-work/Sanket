from datetime import datetime, timezone
from fastapi import APIRouter

from app.core.config import get_settings
from app.core.db import check_db_health
from app.core.deploy_check import app_env
from app.core.redis_client import check_redis_health

router = APIRouter(tags=["health"])


@router.get("/health/live")
def get_liveness() -> dict:
    """Process is up. Never touches the database, so platform health checks and keep-alive
    pings do not keep a scale-to-zero database (Neon) awake and use up its compute hours."""
    return {"status": "alive", "timestamp": datetime.now(timezone.utc).isoformat()}


@router.get("/health")
def get_health() -> dict:
    """Report health of the API and database; Redis is reported but optional."""
    settings = get_settings()
    db_status = check_db_health()
    redis_status = check_redis_health()

    # Redis is optional: no request path depends on it (intake runs canonicalisation as a
    # FastAPI background task). Its absence is reported but does not degrade the service.
    if redis_status["status"] != "healthy":
        redis_status = {**redis_status, "optional": "true"}
    overall_healthy = db_status["status"] == "healthy"
    overall_status = "healthy" if overall_healthy else "degraded"

    return {
        "status": overall_status,
        "service": settings.app_name,
        "version": settings.app_version,
        # "demo" makes the web app show its synthetic-data banner.
        "app_env": app_env(settings),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "components": {
            "api": {"status": "healthy", "detail": "FastAPI process running"},
            "database": db_status,
            "redis": redis_status,
        },
    }
