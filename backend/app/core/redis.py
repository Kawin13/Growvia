"""Async Redis client lifecycle and health probe."""
import time

from redis.asyncio import Redis

from app.core.config import get_settings

_redis_client: Redis | None = None


async def init_redis() -> Redis:
    """Initialize shared async Redis connection pool."""
    global _redis_client
    if _redis_client is None:
        settings = get_settings()
        _redis_client = Redis.from_url(
            settings.REDIS_URL,
            max_connections=settings.REDIS_MAX_CONNECTIONS,
            decode_responses=True,
            socket_connect_timeout=0.3,
            socket_timeout=0.5,
        )
    return _redis_client


async def close_redis() -> None:
    """Close Redis pool on app shutdown."""
    global _redis_client
    if _redis_client is not None:
        await _redis_client.aclose()
        _redis_client = None


async def get_redis() -> Redis:
    """FastAPI dependency returning initialized Redis client."""
    return await init_redis()


async def check_redis_health() -> dict[str, str | float]:
    """Ping Redis to verify connectivity."""
    started = time.perf_counter()
    try:
        client = await init_redis()
        pong = await client.ping()
        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        return {"status": "ok" if pong else "error", "latency_ms": latency_ms}
    except Exception as exc:  # noqa: BLE001
        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        return {
            "status": "error",
            "latency_ms": latency_ms,
            "detail": f"{type(exc).__name__}: {exc}",
        }
