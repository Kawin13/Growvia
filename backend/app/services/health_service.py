"""Health check business logic verifying real downstream dependencies."""
from app.core.config import get_settings
from app.core.database import check_database_health
from app.core.redis import check_redis_health
from app.core.supabase_auth import check_supabase_auth_health
from app.schemas.health import DependencyCheck, LiveHealthResponse, ReadyHealthResponse


async def get_liveness() -> LiveHealthResponse:
    """Return process liveness metadata."""
    settings = get_settings()
    return LiveHealthResponse(
        status="ok",
        service=settings.APP_NAME,
        version=settings.APP_VERSION,
        environment=settings.APP_ENV,
    )


async def get_readiness() -> tuple[ReadyHealthResponse, bool]:
    """Verify live PostgreSQL, Redis, and (when configured) Supabase Auth connectivity."""
    settings = get_settings()
    db_result = await check_database_health()
    redis_result = await check_redis_health()
    supa_result = await check_supabase_auth_health()

    deps: dict[str, DependencyCheck] = {
        "database": DependencyCheck(**db_result),  # type: ignore[arg-type]
        "redis": DependencyCheck(**redis_result),  # type: ignore[arg-type]
    }
    if supa_result is not None:
        deps["supabase_auth"] = DependencyCheck(**supa_result)  # type: ignore[arg-type]

    all_ok = all(item.status == "ok" for item in deps.values())
    response = ReadyHealthResponse(
        status="ok" if all_ok else "degraded",
        service=settings.APP_NAME,
        version=settings.APP_VERSION,
        dependencies=deps,
    )
    return response, all_ok
