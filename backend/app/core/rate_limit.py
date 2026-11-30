"""Rate limiting helper backed by Redis with safe in-memory fallback."""
import logging
import time
from collections import defaultdict

from fastapi import Request, status

from app.core.exceptions import AppException
from app.core.redis import init_redis

logger = logging.getLogger("growvia.ratelimit")

_memory_buckets: dict[str, list[float]] = defaultdict(list)


class RateLimitExceededError(AppException):
    def __init__(self, retry_after: int = 60) -> None:
        super().__init__(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "RATE_LIMIT_EXCEEDED",
            "Too many requests. Please wait and try again.",
            {"retry_after_seconds": retry_after},
        )


def reset_memory_rate_limits() -> None:
    """Reset in-memory fallback buckets (used in test fixtures)."""
    _memory_buckets.clear()


async def enforce_rate_limit(
    request: Request,
    bucket: str,
    limit: int,
    window_seconds: int = 60,
    identifier: str | None = None,
) -> None:
    """Enforce a per-IP/identifier rate limit using Redis or in-memory fallback."""
    client_ip = request.client.host if request.client else "unknown"
    key = f"rl:{bucket}:{client_ip}:{identifier or ''}"

    try:
        redis = await init_redis()
        count = await redis.incr(key)
        if count == 1:
            await redis.expire(key, window_seconds)
        if count > limit:
            ttl = await redis.ttl(key)
            raise RateLimitExceededError(retry_after=max(int(ttl or window_seconds), 1))
        return
    except RateLimitExceededError:
        raise
    except Exception as exc:  # noqa: BLE001
        logger.debug("redis_ratelimit_fallback", extra={"error": str(exc)})

    now = time.monotonic()
    cutoff = now - window_seconds
    timestamps = [ts for ts in _memory_buckets[key] if ts > cutoff]
    if len(timestamps) >= limit:
        _memory_buckets[key] = timestamps
        raise RateLimitExceededError(retry_after=window_seconds)
    timestamps.append(now)
    _memory_buckets[key] = timestamps
