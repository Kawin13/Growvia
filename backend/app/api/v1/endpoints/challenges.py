"""Phase 10 Daily Skill Challenges & Daily Engagement Dashboard API endpoints."""
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_roles
from app.core.database import get_db
from app.models.profile import Profile
from app.models.user import User, UserRole
from app.schemas.challenges import (
    ChallengeSubmissionCreate,
    ChallengeSubmissionPublic,
    ChallengeSubmissionReview,
    DailyDashboardResponse,
    SkillChallengeAdminPublic,
    SkillChallengeCreate,
    SkillChallengePublic,
    SkillChallengeUpdate,
)
from app.services.challenge_service import ChallengeService
from app.services.dashboard_service import DashboardService

router = APIRouter(tags=["Challenges & Engagement"])

ReviewerGuard = Annotated[
    User | Profile,
    Depends(require_roles(UserRole.ADMIN.value, UserRole.MODERATOR.value)),
]


@router.get(
    "/dashboard/daily",
    response_model=DailyDashboardResponse,
    summary="Fetch real backend-derived daily engagement hub for the authenticated student",
)
async def get_daily_dashboard(
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DailyDashboardResponse:
    return await DashboardService(db).get_daily_dashboard(current_user)


@router.get(
    "/challenges",
    response_model=list[SkillChallengePublic],
    summary="Browse available skill challenges across core domains",
)
async def list_challenges(
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    category: str | None = Query(default=None),
) -> list[SkillChallengePublic]:
    return await ChallengeService(db).list_available_challenges(
        current_user, category=category
    )


@router.get(
    "/challenges/{challenge_id}",
    response_model=SkillChallengePublic,
    summary="View challenge instructions (viewing never awards credits)",
)
async def get_challenge(
    challenge_id: uuid.UUID,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> SkillChallengePublic:
    return await ChallengeService(db).get_challenge_detail(current_user, challenge_id)


@router.post(
    "/challenges/{challenge_id}/submit",
    response_model=ChallengeSubmissionPublic,
    status_code=status.HTTP_201_CREATED,
    summary="Submit an objective or subjective challenge attempt",
)
async def submit_challenge(
    challenge_id: uuid.UUID,
    payload: ChallengeSubmissionCreate,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ChallengeSubmissionPublic:
    return await ChallengeService(db).submit_challenge(
        current_user, challenge_id, payload
    )


@router.get(
    "/admin/challenges",
    response_model=list[SkillChallengeAdminPublic],
    summary="List all skill challenges with submission & pending-review counts",
)
async def admin_list_challenges(
    _admin: ReviewerGuard,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[SkillChallengeAdminPublic]:
    return await ChallengeService(db).list_admin_challenges()


@router.post(
    "/admin/challenges",
    response_model=SkillChallengeAdminPublic,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new objective or subjective skill challenge",
)
async def admin_create_challenge(
    payload: SkillChallengeCreate,
    admin_user: ReviewerGuard,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> SkillChallengeAdminPublic:
    return await ChallengeService(db).create_challenge(admin_user, payload)


@router.patch(
    "/admin/challenges/{challenge_id}",
    response_model=SkillChallengeAdminPublic,
    summary="Update or publish/archive a skill challenge",
)
async def admin_update_challenge(
    challenge_id: uuid.UUID,
    payload: SkillChallengeUpdate,
    admin_user: ReviewerGuard,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> SkillChallengeAdminPublic:
    return await ChallengeService(db).update_challenge(
        admin_user, challenge_id, payload
    )


@router.get(
    "/admin/challenges/submissions/pending",
    response_model=list[ChallengeSubmissionPublic],
    summary="List subjective challenge submissions awaiting reviewer evaluation",
)
async def admin_list_pending_submissions(
    _admin: ReviewerGuard,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[ChallengeSubmissionPublic]:
    return await ChallengeService(db).list_pending_submissions()


@router.post(
    "/admin/challenges/submissions/{submission_id}/review",
    response_model=ChallengeSubmissionPublic,
    summary="Evaluate a subjective challenge submission and issue eligible credit reward",
)
async def admin_review_submission(
    submission_id: uuid.UUID,
    payload: ChallengeSubmissionReview,
    reviewer: ReviewerGuard,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ChallengeSubmissionPublic:
    return await ChallengeService(db).review_submission(
        reviewer, submission_id, payload
    )
