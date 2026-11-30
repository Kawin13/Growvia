"""Peer discovery and rule-based matching endpoints."""
import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_optional_current_user
from app.core.database import get_db
from app.models.profile import Profile
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.discovery import DiscoverStudentCard
from app.services.discovery_service import DiscoveryService

router = APIRouter(prefix="/discover", tags=["Discovery & Matching"])


@router.get(
    "/students",
    response_model=PaginatedResponse[DiscoverStudentCard],
    summary="Search, filter & match compatible peer students across India",
)
async def discover_students(
    viewer: Annotated[User | Profile | None, Depends(get_optional_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    mode: Literal["browse", "matches"] = Query(default="browse"),
    q: str | None = Query(default=None, max_length=120),
    skill_id: uuid.UUID | None = Query(default=None),
    skill_slug: str | None = Query(default=None, max_length=80),
    college_id: uuid.UUID | None = Query(default=None),
    state: str | None = Query(default=None, max_length=100),
    city: str | None = Query(default=None, max_length=100),
    proficiency: Literal["beginner", "intermediate", "advanced"] | None = Query(default=None),
    learning_format: Literal[
        "one_on_one", "group_study", "project_based", "async_review", "flexible"
    ]
    | None = Query(default=None),
    min_availability_hours: int | None = Query(default=None, ge=0, le=60),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=24),
) -> PaginatedResponse[DiscoverStudentCard]:
    service = DiscoveryService(db)
    return await service.discover_students(
        viewer=viewer,
        mode=mode,
        q=q,
        skill_id=skill_id,
        skill_slug=skill_slug,
        college_id=college_id,
        state=state,
        city=city,
        proficiency=proficiency,
        learning_format=learning_format,
        min_availability_hours=min_availability_hours,
        page=page,
        page_size=page_size,
    )
