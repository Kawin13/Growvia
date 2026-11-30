"""Health check endpoints for liveness and PostgreSQL/Redis readiness."""
from fastapi import APIRouter, Response, status

from app.schemas.health import LiveHealthResponse, ReadyHealthResponse
from app.services.health_service import get_liveness, get_readiness

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("/live", response_model=LiveHealthResponse, summary="Process liveness check")
async def liveness() -> LiveHealthResponse:
    """Return 200 OK when the API process is alive."""
    return await get_liveness()


@router.get(
    "/ready",
    response_model=ReadyHealthResponse,
    summary="Dependency readiness check (PostgreSQL & Redis)",
)
async def readiness(response: Response) -> ReadyHealthResponse:
    """Verify real connectivity to PostgreSQL and Redis."""
    result, all_ok = await get_readiness()
    if not all_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return result
