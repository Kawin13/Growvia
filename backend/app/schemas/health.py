"""Health check response schemas."""
from typing import Literal

from pydantic import BaseModel


class DependencyCheck(BaseModel):
    status: Literal["ok", "error"]
    latency_ms: float
    detail: str | None = None


class LiveHealthResponse(BaseModel):
    status: Literal["ok"]
    service: str
    version: str
    environment: str


class ReadyHealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    service: str
    version: str
    dependencies: dict[str, DependencyCheck]
