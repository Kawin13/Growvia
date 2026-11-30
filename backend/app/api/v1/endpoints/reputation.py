"""Reputation, badge evaluation, multi-dimensional reviews & portfolio API endpoints."""
import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_optional_current_user
from app.core.database import get_db
from app.models.profile import Profile
from app.models.user import User
from app.schemas.reputation import (
    BadgeDefinitionPublic,
    PortfolioItemCreate,
    PortfolioItemPublic,
    PortfolioItemUpdate,
    PublicPortfolioBundle,
    ReputationSummaryPublic,
)
from app.schemas.sessions_messaging import SessionReviewCreate, SessionReviewPublic
from app.services.reputation_service import ReputationService

router = APIRouter(tags=["Reputation & Portfolio"])


@router.get(
    "/reputation/badges",
    response_model=list[BadgeDefinitionPublic],
    summary="List canonical platform badge definitions and award criteria",
)
async def list_badge_definitions(
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[BadgeDefinitionPublic]:
    return await ReputationService(db).list_badge_definitions()


@router.get(
    "/reputation/me",
    response_model=ReputationSummaryPublic,
    summary="Get current student's verified reputation summary and earned badges",
)
async def get_my_reputation(
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ReputationSummaryPublic:
    svc = ReputationService(db)
    await svc.evaluate_and_award_badges(current_user.id)
    await db.commit()
    return await svc.compute_reputation(current_user.id)


@router.get(
    "/reputation/users/{user_id}",
    response_model=ReputationSummaryPublic,
    summary="Get reputation metrics and earned badges for a student",
)
async def get_user_reputation(
    user_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ReputationSummaryPublic:
    return await ReputationService(db).compute_reputation(user_id)


@router.post(
    "/reputation/sessions/{session_id}/reviews",
    response_model=SessionReviewPublic,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a multi-dimensional review for a completed session",
)
async def submit_session_review(
    session_id: uuid.UUID,
    payload: SessionReviewCreate,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> SessionReviewPublic:
    return await ReputationService(db).submit_review(current_user, session_id, payload)


@router.get(
    "/portfolio/me/items",
    response_model=list[PortfolioItemPublic],
    summary="List all portfolio entries owned by the authenticated student (public and private)",
)
async def list_my_portfolio_items(
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[PortfolioItemPublic]:
    return await ReputationService(db).list_my_items(current_user)


@router.post(
    "/portfolio/me/items",
    response_model=PortfolioItemPublic,
    status_code=status.HTTP_201_CREATED,
    summary="Create a portfolio entry (project, certification, achievement, milestone, challenge)",
)
async def create_portfolio_item(
    payload: PortfolioItemCreate,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PortfolioItemPublic:
    return await ReputationService(db).create_item(current_user, payload)


@router.patch(
    "/portfolio/me/items/{item_id}",
    response_model=PortfolioItemPublic,
    summary="Update a student's own portfolio entry or toggle its public visibility",
)
async def update_portfolio_item(
    item_id: uuid.UUID,
    payload: PortfolioItemUpdate,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PortfolioItemPublic:
    return await ReputationService(db).update_item(current_user, item_id, payload)


@router.delete(
    "/portfolio/me/items/{item_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a student's own portfolio entry",
)
async def delete_portfolio_item(
    item_id: uuid.UUID,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    await ReputationService(db).delete_item(current_user, item_id)


@router.get(
    "/portfolio/{username}/export",
    summary="Download a privacy-safe student portfolio in Markdown or JSON format",
)
async def export_student_portfolio(
    username: str,
    viewer: Annotated[User | Profile | None, Depends(get_optional_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    format: Literal["markdown", "json"] = Query(default="markdown"),
) -> Response:
    svc = ReputationService(db)
    bundle = await svc.get_public_portfolio_bundle(username, viewer=viewer)
    safe_name = bundle.username.replace('"', "")
    if format == "json":
        return Response(
            content=bundle.model_dump_json(indent=2),
            media_type="application/json",
            headers={
                "Content-Disposition": f'attachment; filename="growvia-portfolio-{safe_name}.json"'
            },
        )
    markdown = svc.export_portfolio_markdown(bundle)
    return Response(
        content=markdown,
        media_type="text/markdown; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="growvia-portfolio-{safe_name}.md"'
        },
    )


@router.get(
    "/portfolio/{username}",
    response_model=PublicPortfolioBundle,
    summary="Get a student's public portfolio bundle respecting privacy controls",
)
async def get_public_portfolio(
    username: str,
    viewer: Annotated[User | Profile | None, Depends(get_optional_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PublicPortfolioBundle:
    return await ReputationService(db).get_public_portfolio_bundle(username, viewer=viewer)
