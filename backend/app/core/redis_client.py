import time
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
            socket_connect_timeout=1,
            socket_timeout=1,
            decode_responses=True,
        )
    return _redis_client


# Redis is optional (nothing depends on it), so its status is cached: an unreachable Redis
# must not make every /health call (load balancers, the web app's banner check) wait.
_HEALTH_TTL_SECONDS = 30.0
_health_cache: tuple[float, dict[str, str]] | None = None


def check_redis_health() -> dict[str, str]:
    """PING Redis (result cached for 30 s) and return the component status."""
    global _health_cache
    now = time.monotonic()
    if _health_cache is not None and now - _health_cache[0] < _HEALTH_TTL_SECONDS:
        return _health_cache[1]
    result = _ping()
    _health_cache = (now, result)
    return result


def _ping() -> dict[str, str]:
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
