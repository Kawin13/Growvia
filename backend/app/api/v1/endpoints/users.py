"""Authenticated student profile, skill management, blocking & onboarding endpoints."""
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_token_payload
from app.core.database import get_db
from app.models.profile import Profile
from app.models.user import User
from app.schemas.common import MessageResponse
from app.schemas.discovery import BlockedUserInfo
from app.schemas.requests import ContentReportCreate, ContentReportPublic
from app.schemas.skill import UserSkillBulkUpdate, UserSkillCreate, UserSkillPublic
from app.schemas.user import ProfileUpdateRequest, UserPublic
from app.services.auth_service import AuthService
from app.services.discovery_service import DiscoveryService
from app.services.request_service import RequestService
from app.services.skill_service import SkillService

router = APIRouter(prefix="/users", tags=["Users"])


@router.patch(
    "/me",
    response_model=UserPublic,
    summary="Update authenticated student profile, preferences, visibility & onboarding status",
)
async def update_my_profile(
    payload: ProfileUpdateRequest,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    token_payload: Annotated[dict, Depends(get_token_payload)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> UserPublic:
    service = AuthService(db)
    if isinstance(current_user, Profile):
        return await service.update_supabase_profile(current_user, payload, token_payload)
    return await service.update_profile(current_user, payload)


@router.get(
    "/me/skills",
    response_model=list[UserSkillPublic],
    summary="List authenticated student's teach and learn skills",
)
async def get_my_skills(
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[UserSkillPublic]:
    service = SkillService(db)
    return await service.list_user_skills(current_user.id)


@router.post(
    "/me/skills",
    response_model=UserSkillPublic,
    summary="Add or update a single teach/learn skill for the authenticated student",
)
async def upsert_my_skill(
    payload: UserSkillCreate,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> UserSkillPublic:
    service = SkillService(db)
    return await service.add_or_update_user_skill(current_user.id, payload)


@router.put(
    "/me/skills",
    response_model=list[UserSkillPublic],
    summary="Replace all teach and learn skills for the authenticated student",
)
async def replace_my_skills(
    payload: UserSkillBulkUpdate,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[UserSkillPublic]:
    service = SkillService(db)
    return await service.replace_user_skills(current_user.id, payload)


@router.delete(
    "/me/skills/{user_skill_id}",
    response_model=MessageResponse,
    summary="Remove one skill from the authenticated student's profile",
)
async def delete_my_skill(
    user_skill_id: uuid.UUID,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MessageResponse:
    service = SkillService(db)
    await service.delete_user_skill(current_user.id, user_skill_id)
    return MessageResponse(message="Skill removed from your profile.")


@router.get(
    "/me/blocks",
    response_model=list[BlockedUserInfo],
    summary="List students blocked by the authenticated user",
)
async def list_my_blocks(
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[BlockedUserInfo]:
    return await DiscoveryService(db).list_blocked_users(current_user.id)


@router.post(
    "/{user_id}/block",
    response_model=MessageResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Block a student from discovery, matching, and profile interactions",
)
async def block_user(
    user_id: uuid.UUID,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MessageResponse:
    await DiscoveryService(db).block_user(current_user.id, user_id)
    return MessageResponse(message="User blocked.")


@router.delete(
    "/{user_id}/block",
    response_model=MessageResponse,
    summary="Unblock a student",
)
async def unblock_user(
    user_id: uuid.UUID,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MessageResponse:
    await DiscoveryService(db).unblock_user(current_user.id, user_id)
    return MessageResponse(message="User unblocked.")


@router.post(
    "/{user_id}/report",
    response_model=ContentReportPublic,
    status_code=status.HTTP_201_CREATED,
    summary="Report a student account for moderation review",
)
async def report_user(
    user_id: uuid.UUID,
    payload: ContentReportCreate,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ContentReportPublic:
    return await RequestService(db).report_target(
        current_user,
        target_type="user",
        target_id=user_id,
        payload=payload,
    )
