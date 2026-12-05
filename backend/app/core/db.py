from typing import Optional
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from app.core.config import get_settings

_engine: Optional[Engine] = None


def get_engine() -> Optional[Engine]:
    """Lazily initialize and return the SQLAlchemy engine if DATABASE_URL is configured."""
    global _engine
    settings = get_settings()
    if not settings.database_url:
        return None
    if _engine is None:
        _engine = create_engine(
            settings.database_url,
            pool_pre_ping=True,
            connect_args={"connect_timeout": 3},
        )
    return _engine


def check_db_health() -> dict[str, str]:
    """Execute a trivial query against PostgreSQL and return component status."""
    settings = get_settings()
    if not settings.database_url:
        return {"status": "not_configured", "detail": "DATABASE_URL is not set"}

    engine = get_engine()
    if engine is None:
        return {"status": "not_configured", "detail": "Database engine unavailable"}

    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            ext_row = conn.execute(
                text("SELECT 1 FROM pg_extension WHERE extname = 'vector'")
            ).first()
            if ext_row is None:
                return {
                    "status": "degraded",
                    "detail": "Connected to PostgreSQL, but pgvector extension is not enabled",
                }
        return {"status": "healthy", "detail": "PostgreSQL + pgvector reachable"}
    except Exception as exc:
        return {"status": "unhealthy", "detail": str(exc)}
