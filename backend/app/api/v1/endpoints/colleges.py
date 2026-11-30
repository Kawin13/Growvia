"""College search, filtering, and manual addition request endpoints."""
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_roles
from app.core.database import get_db
from app.models.profile import Profile
from app.models.user import User, UserRole
from app.schemas.college import (
    CollegeFiltersResponse,
    CollegePublic,
    CollegeRequestCreate,
    CollegeRequestPublic,
    CollegeRequestReview,
)
from app.schemas.common import PaginatedResponse
from app.services.college_service import CollegeService

router = APIRouter(prefix="/colleges", tags=["Colleges"])


@router.get(
    "",
    response_model=PaginatedResponse[CollegePublic],
    summary="Search Indian colleges with city, state & verification filters",
)
async def search_colleges(
    db: Annotated[AsyncSession, Depends(get_db)],
    q: str | None = Query(default=None, max_length=120),
    state: str | None = Query(default=None, max_length=100),
    city: str | None = Query(default=None, max_length=100),
    institution_type: str | None = Query(default=None, max_length=32),
    verification_status: str | None = Query(default=None, max_length=32),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
) -> PaginatedResponse[CollegePublic]:
    service = CollegeService(db)
    return await service.search_colleges(
        q=q,
        state=state,
        city=city,
        institution_type=institution_type,
        verification_status=verification_status,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/filters",
    response_model=CollegeFiltersResponse,
    summary="Distinct states and cities available in the college directory",
)
async def college_filters(
    db: Annotated[AsyncSession, Depends(get_db)],
    state: str | None = Query(default=None, max_length=100),
) -> CollegeFiltersResponse:
    service = CollegeService(db)
    return await service.get_filter_options(state=state)


@router.post(
    "/requests",
    response_model=CollegeRequestPublic,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a manual request to add a college across India",
)
async def submit_college_request(
    payload: CollegeRequestCreate,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CollegeRequestPublic:
    service = CollegeService(db)
    return await service.submit_college_request(current_user.id, payload)


@router.get(
    "/requests/me",
    response_model=list[CollegeRequestPublic],
    summary="List current student's manual college addition requests",
)
async def list_my_college_requests(
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[CollegeRequestPublic]:
    service = CollegeService(db)
    return await service.list_my_requests(current_user.id)


@router.get(
    "/requests/pending",
    response_model=list[CollegeRequestPublic],
    summary="List pending college requests for moderator/admin review",
)
async def list_pending_college_requests(
    _mod: Annotated[
        User | Profile,
        Depends(require_roles(UserRole.ADMIN.value, UserRole.MODERATOR.value)),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[CollegeRequestPublic]:
    service = CollegeService(db)
    return await service.list_pending_requests()


@router.post(
    "/requests/{request_id}/review",
    response_model=CollegeRequestPublic,
    summary="Approve or reject a manual college addition request",
)
async def review_college_request(
    request_id: uuid.UUID,
    payload: CollegeRequestReview,
    reviewer: Annotated[
        User | Profile,
        Depends(require_roles(UserRole.ADMIN.value, UserRole.MODERATOR.value)),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CollegeRequestPublic:
    service = CollegeService(db)
    return await service.review_request(request_id, reviewer.id, payload)
