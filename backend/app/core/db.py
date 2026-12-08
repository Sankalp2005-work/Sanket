from typing import Generator, Optional
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

_engine: Optional[Engine] = None
_session_factory: Optional[sessionmaker[Session]] = None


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
            # FastAPI runs sync endpoints on up to 40 threads; the default pool of 5 would
            # make requests queue for a connection under a burst of filings.
            pool_size=settings.db_pool_size,
            max_overflow=settings.db_max_overflow,
            pool_timeout=10,
            pool_recycle=1800,
            # Serverless Postgres (e.g. Neon) needs a second or two to wake from scale-to-zero.
            connect_args={"connect_timeout": max(1, int(settings.db_connect_timeout))},
        )
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    """Return a cached SQLAlchemy sessionmaker bound to the configured engine."""
    global _session_factory
    engine = get_engine()
    if engine is None:
        raise RuntimeError("DATABASE_URL is not configured")
    if _session_factory is None:
        _session_factory = sessionmaker(
            bind=engine,
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
        )
    return _session_factory


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a database session."""
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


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
