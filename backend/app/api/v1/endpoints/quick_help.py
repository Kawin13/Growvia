"""Quick Help marketplace & peer response endpoints."""
import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_optional_current_user
from app.core.database import get_db
from app.models.profile import Profile
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.requests import (
    AuditLogPublic,
    ContentReportCreate,
    ContentReportPublic,
    QuickHelpCreate,
    QuickHelpInterestCreate,
    QuickHelpInterestPublic,
    QuickHelpInterestRespond,
    QuickHelpPublic,
    QuickHelpUpdate,
)
from app.schemas.skill import SkillProficiency
from app.schemas.user import LearningFormat
from app.services.request_service import RequestService

router = APIRouter(prefix="/quick-help", tags=["Quick Help"])


@router.get(
    "",
    response_model=PaginatedResponse[QuickHelpPublic],
    summary="Browse Quick Help requests with filters and server-side pagination",
)
async def browse_quick_help(
    db: Annotated[AsyncSession, Depends(get_db)],
    viewer: Annotated[User | Profile | None, Depends(get_optional_current_user)] = None,
    scope: Literal["all", "others", "mine"] = Query(default="others"),
    status_filter: str | None = Query(default="open", alias="status"),
    skill_id: uuid.UUID | None = Query(default=None),
    difficulty_level: SkillProficiency | None = Query(default=None),
    preferred_format: LearningFormat | None = Query(default=None),
    q: str | None = Query(default=None, max_length=120),
    page: int = Query(default=1, ge=1, le=500),
    page_size: int = Query(default=12, ge=1, le=30),
) -> PaginatedResponse[QuickHelpPublic]:
    return await RequestService(db).browse_quick_help(
        viewer=viewer,
        scope=scope,
        status=status_filter,
        skill_id=skill_id,
        difficulty_level=difficulty_level,
        preferred_format=preferred_format,
        q=q,
        page=page,
        page_size=page_size,
    )


@router.post(
    "",
    response_model=QuickHelpPublic,
    status_code=status.HTTP_201_CREATED,
    summary="Publish a new Quick Help request",
)
async def create_quick_help(
    payload: QuickHelpCreate,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> QuickHelpPublic:
    return await RequestService(db).create_quick_help(current_user, payload)


@router.patch(
    "/{request_id}",
    response_model=QuickHelpPublic,
    summary="Edit own open Quick Help request",
)
async def update_quick_help(
    request_id: uuid.UUID,
    payload: QuickHelpUpdate,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> QuickHelpPublic:
    return await RequestService(db).update_quick_help(current_user, request_id, payload)


@router.post(
    "/{request_id}/close",
    response_model=QuickHelpPublic,
    summary="Close own Quick Help request",
)
async def close_quick_help(
    request_id: uuid.UUID,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> QuickHelpPublic:
    return await RequestService(db).close_or_cancel_quick_help(
        current_user, request_id, "closed"
    )


@router.post(
    "/{request_id}/cancel",
    response_model=QuickHelpPublic,
    summary="Cancel own Quick Help request",
)
async def cancel_quick_help(
    request_id: uuid.UUID,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> QuickHelpPublic:
    return await RequestService(db).close_or_cancel_quick_help(
        current_user, request_id, "cancelled"
    )


@router.post(
    "/{request_id}/interest",
    response_model=QuickHelpInterestPublic,
    status_code=status.HTTP_201_CREATED,
    summary="Express interest to help on a Quick Help request",
)
async def express_quick_help_interest(
    request_id: uuid.UUID,
    payload: QuickHelpInterestCreate,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> QuickHelpInterestPublic:
    return await RequestService(db).express_interest(current_user, request_id, payload)


@router.post(
    "/{request_id}/interests/{interest_id}/respond",
    response_model=QuickHelpPublic,
    summary="Accept or reject a peer response on own Quick Help request",
)
async def respond_quick_help_interest(
    request_id: uuid.UUID,
    interest_id: uuid.UUID,
    payload: QuickHelpInterestRespond,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> QuickHelpPublic:
    return await RequestService(db).respond_to_interest(
        current_user, request_id, interest_id, payload
    )


@router.post(
    "/{request_id}/report",
    response_model=ContentReportPublic,
    status_code=status.HTTP_201_CREATED,
    summary="Report inappropriate Quick Help content",
)
async def report_quick_help(
    request_id: uuid.UUID,
    payload: ContentReportCreate,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ContentReportPublic:
    return await RequestService(db).report_target(
        current_user,
        target_type="quick_help",
        target_id=request_id,
        payload=payload,
    )


@router.get(
    "/{request_id}/audit",
    response_model=list[AuditLogPublic],
    summary="Get immutable audit history for a Quick Help request",
)
async def get_quick_help_audit(
    request_id: uuid.UUID,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[AuditLogPublic]:
    return await RequestService(db).list_audit_history(
        current_user, entity_type="quick_help", entity_id=request_id
    )
