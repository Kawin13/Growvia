"""Structured Learning Request lifecycle endpoints (PENDING -> COMPLETED)."""
import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.profile import Profile
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.requests import (
    AuditLogPublic,
    ContentReportCreate,
    ContentReportPublic,
    LearningRequestCancel,
    LearningRequestCreate,
    LearningRequestDispute,
    LearningRequestPublic,
    LearningRequestReject,
    LearningRequestSchedule,
)
from app.services.request_service import RequestService

router = APIRouter(prefix="/learning-requests", tags=["Learning Requests"])


@router.get(
    "",
    response_model=PaginatedResponse[LearningRequestPublic],
    summary="List incoming and outgoing learning requests for authenticated student",
)
async def list_learning_requests(
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    box: Literal["all", "incoming", "outgoing"] = Query(default="all"),
    status_filter: str | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1, le=500),
    page_size: int = Query(default=20, ge=1, le=50),
) -> PaginatedResponse[LearningRequestPublic]:
    return await RequestService(db).list_learning_requests(
        current_user,
        box=box,
        status=status_filter,
        page=page,
        page_size=page_size,
    )


@router.post(
    "",
    response_model=LearningRequestPublic,
    status_code=status.HTTP_201_CREATED,
    summary="Request a learning session from another student's profile",
)
async def create_learning_request(
    payload: LearningRequestCreate,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> LearningRequestPublic:
    return await RequestService(db).create_learning_request(current_user, payload)


@router.post(
    "/{request_id}/accept",
    response_model=LearningRequestPublic,
    summary="Mentor accepts a pending learning request",
)
async def accept_learning_request(
    request_id: uuid.UUID,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> LearningRequestPublic:
    return await RequestService(db).accept_learning_request(current_user, request_id)


@router.post(
    "/{request_id}/reject",
    response_model=LearningRequestPublic,
    summary="Mentor rejects a pending learning request",
)
async def reject_learning_request(
    request_id: uuid.UUID,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    payload: LearningRequestReject = LearningRequestReject(),
) -> LearningRequestPublic:
    return await RequestService(db).reject_learning_request(current_user, request_id, payload)


@router.post(
    "/{request_id}/schedule",
    response_model=LearningRequestPublic,
    summary="Schedule an accepted learning session",
)
async def schedule_learning_request(
    request_id: uuid.UUID,
    payload: LearningRequestSchedule,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> LearningRequestPublic:
    return await RequestService(db).schedule_learning_request(current_user, request_id, payload)


@router.post(
    "/{request_id}/confirm-completion",
    response_model=LearningRequestPublic,
    summary="Confirm session completion (requires both learner & mentor confirmation)",
)
async def confirm_learning_completion(
    request_id: uuid.UUID,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> LearningRequestPublic:
    return await RequestService(db).confirm_learning_completion(current_user, request_id)


@router.post(
    "/{request_id}/cancel",
    response_model=LearningRequestPublic,
    summary="Cancel a pending, accepted, or scheduled learning request",
)
async def cancel_learning_request(
    request_id: uuid.UUID,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    payload: LearningRequestCancel = LearningRequestCancel(),
) -> LearningRequestPublic:
    return await RequestService(db).cancel_learning_request(current_user, request_id, payload)


@router.post(
    "/{request_id}/dispute",
    response_model=LearningRequestPublic,
    summary="Flag a learning session as disputed",
)
async def dispute_learning_request(
    request_id: uuid.UUID,
    payload: LearningRequestDispute,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> LearningRequestPublic:
    return await RequestService(db).dispute_learning_request(current_user, request_id, payload)


@router.post(
    "/{request_id}/report",
    response_model=ContentReportPublic,
    status_code=status.HTTP_201_CREATED,
    summary="Report inappropriate learning request content",
)
async def report_learning_request(
    request_id: uuid.UUID,
    payload: ContentReportCreate,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ContentReportPublic:
    return await RequestService(db).report_target(
        current_user,
        target_type="learning_request",
        target_id=request_id,
        payload=payload,
    )


@router.get(
    "/{request_id}/audit",
    response_model=list[AuditLogPublic],
    summary="Get immutable audit history for a learning request",
)
async def get_learning_request_audit(
    request_id: uuid.UUID,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[AuditLogPublic]:
    return await RequestService(db).list_audit_history(
        current_user, entity_type="learning_request", entity_id=request_id
    )
