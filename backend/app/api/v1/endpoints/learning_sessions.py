"""Learning session scheduling, confirmation, rescheduling, completion & review endpoints."""
import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.exceptions import ForbiddenError, NotFoundError
from app.models.profile import Profile
from app.models.user import User, UserRole
from app.repositories.request_repository import RequestRepository
from app.schemas.common import PaginatedResponse
from app.schemas.requests import AuditLogPublic
from app.schemas.sessions_messaging import (
    LearningSessionPublic,
    SessionCreate,
    SessionDisputePayload,
    SessionReasonPayload,
    SessionReschedule,
    SessionReviewCreate,
    SessionReviewPublic,
)
from app.services.session_service import SessionService

router = APIRouter(prefix="/learning-sessions", tags=["Learning Sessions"])


@router.get(
    "",
    response_model=PaginatedResponse[LearningSessionPublic],
    summary="List scheduled, active, and historical learning sessions",
)
async def list_learning_sessions(
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    status_filter: str | None = Query(default=None, alias="status"),
    role: Literal["all", "mentor", "learner"] = Query(default="all"),
    page: int = Query(default=1, ge=1, le=500),
    page_size: int = Query(default=20, ge=1, le=50),
) -> PaginatedResponse[LearningSessionPublic]:
    return await SessionService(db).list_sessions(
        current_user, status=status_filter, role=role, page=page, page_size=page_size
    )


@router.post(
    "",
    response_model=LearningSessionPublic,
    status_code=status.HTTP_201_CREATED,
    summary="Schedule a new timezone-aware learning session",
)
async def create_learning_session(
    payload: SessionCreate,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> LearningSessionPublic:
    return await SessionService(db).create_session(current_user, payload)


@router.get(
    "/{session_id}",
    response_model=LearningSessionPublic,
    summary="Get details for a specific learning session",
)
async def get_learning_session(
    session_id: uuid.UUID,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> LearningSessionPublic:
    return await SessionService(db).get_session(current_user, session_id)


@router.post(
    "/{session_id}/confirm-availability",
    response_model=LearningSessionPublic,
    summary="Confirm participant availability (transitions to confirmed once both confirm)",
)
async def confirm_session_availability(
    session_id: uuid.UUID,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> LearningSessionPublic:
    return await SessionService(db).confirm_availability(current_user, session_id)


@router.post(
    "/{session_id}/reschedule",
    response_model=LearningSessionPublic,
    summary="Reschedule a learning session while checking participant time conflicts",
)
async def reschedule_learning_session(
    session_id: uuid.UUID,
    payload: SessionReschedule,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> LearningSessionPublic:
    return await SessionService(db).reschedule_session(current_user, session_id, payload)


@router.post(
    "/{session_id}/cancel",
    response_model=LearningSessionPublic,
    summary="Cancel a scheduled or requested learning session",
)
async def cancel_learning_session(
    session_id: uuid.UUID,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    payload: SessionReasonPayload = SessionReasonPayload(),
) -> LearningSessionPublic:
    return await SessionService(db).cancel_session(current_user, session_id, payload)


@router.post(
    "/{session_id}/confirm-completion",
    response_model=LearningSessionPublic,
    summary="Confirm session completion (requires both learner & mentor confirmation)",
)
async def confirm_session_completion(
    session_id: uuid.UUID,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> LearningSessionPublic:
    return await SessionService(db).confirm_completion(current_user, session_id)


@router.post(
    "/{session_id}/dispute",
    response_model=LearningSessionPublic,
    summary="Submit a dispute against a learning session",
)
async def dispute_learning_session(
    session_id: uuid.UUID,
    payload: SessionDisputePayload,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> LearningSessionPublic:
    return await SessionService(db).dispute_session(current_user, session_id, payload)


@router.post(
    "/{session_id}/reviews",
    response_model=SessionReviewPublic,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a verified rating & review for a completed session",
)
async def review_learning_session(
    session_id: uuid.UUID,
    payload: SessionReviewCreate,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> SessionReviewPublic:
    return await SessionService(db).submit_review(current_user, session_id, payload)


@router.get(
    "/{session_id}/audit",
    response_model=list[AuditLogPublic],
    summary="Get immutable audit history for a learning session",
)
async def get_session_audit(
    session_id: uuid.UUID,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[AuditLogPublic]:
    svc = SessionService(db)
    sess = await svc._get_session_or_404(session_id)
    if sess is None:
        raise NotFoundError("Learning session not found.")
    is_mod = current_user.role in (UserRole.ADMIN.value, UserRole.MODERATOR.value)
    if not is_mod and current_user.id not in (sess.mentor_id, sess.learner_id):
        raise ForbiddenError("Only session participants can view this audit trail.")
    rows = await RequestRepository(db).list_audits("skill_session", session_id)
    return [AuditLogPublic.model_validate(r) for r in rows]
