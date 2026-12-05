from typing import Optional
import redis

from app.core.config import get_settings

_redis_client: Optional[redis.Redis] = None


def get_redis_client() -> Optional[redis.Redis]:
    """Lazily initialize and return a Redis client if REDIS_URL is configured."""
    global _redis_client
    settings = get_settings()
    if not settings.redis_url:
        return None
    if _redis_client is None:
        _redis_client = redis.Redis.from_url(
            settings.redis_url,
            socket_connect_timeout=3,
            socket_timeout=3,
            decode_responses=True,
        )
    return _redis_client


def check_redis_health() -> dict[str, str]:
    """Send a PING command to Redis and return component status."""
    settings = get_settings()
    if not settings.redis_url:
        return {"status": "not_configured", "detail": "REDIS_URL is not set"}

    client = get_redis_client()
    if client is None:
        return {"status": "not_configured", "detail": "Redis client unavailable"}

    try:
        pong = client.ping()
        if pong:
            return {"status": "healthy", "detail": "Redis PING succeeded"}
        return {"status": "unhealthy", "detail": "Redis PING returned false"}
    except Exception as exc:
        return {"status": "unhealthy", "detail": str(exc)}
