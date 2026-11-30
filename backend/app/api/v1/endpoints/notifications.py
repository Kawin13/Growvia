"""In-app workflow notification endpoints."""
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.profile import Profile
from app.models.user import User
from app.schemas.challenges import (
    NotificationPreferencePublic,
    NotificationPreferenceUpdate,
)
from app.schemas.common import MessageResponse
from app.schemas.requests import NotificationListResponse, NotificationPublic
from app.services.challenge_service import ChallengeService
from app.services.request_service import RequestService

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get(
    "",
    response_model=NotificationListResponse,
    summary="List notifications and unread badge count for authenticated user",
)
async def list_notifications(
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    unread_only: bool = Query(default=False),
    page: int = Query(default=1, ge=1, le=500),
    page_size: int = Query(default=20, ge=1, le=50),
) -> NotificationListResponse:
    return await RequestService(db).list_notifications(
        current_user,
        unread_only=unread_only,
        page=page,
        page_size=page_size,
    )


@router.post(
    "/{notification_id}/read",
    response_model=NotificationPublic,
    summary="Mark a single notification as read",
)
async def mark_notification_read(
    notification_id: uuid.UUID,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> NotificationPublic:
    return await RequestService(db).mark_notification_read(current_user, notification_id)


@router.post(
    "/read-all",
    response_model=MessageResponse,
    summary="Mark all unread notifications as read",
)
async def mark_all_notifications_read(
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MessageResponse:
    count = await RequestService(db).mark_all_notifications_read(current_user)
    return MessageResponse(message=f"Marked {count} notifications as read.")


@router.get(
    "/preferences",
    response_model=NotificationPreferencePublic,
    summary="Get student's notification channel & category preferences",
)
async def get_notification_preferences(
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> NotificationPreferencePublic:
    return await ChallengeService(db).get_notification_preferences(current_user)


@router.put(
    "/preferences",
    response_model=NotificationPreferencePublic,
    summary="Configure notification preferences (email requires configured SMTP provider)",
)
async def update_notification_preferences(
    payload: NotificationPreferenceUpdate,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> NotificationPreferencePublic:
    return await ChallengeService(db).update_notification_preferences(
        current_user, payload
    )
