"""Canonical skill taxonomy and category endpoints."""
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.skill import SkillCategoryPublic, SkillPublic
from app.services.skill_service import SkillService

router = APIRouter(prefix="/skills", tags=["Skills"])


@router.get(
    "/categories",
    response_model=list[SkillCategoryPublic],
    summary="List active skill categories from PostgreSQL",
)
async def list_skill_categories(
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[SkillCategoryPublic]:
    service = SkillService(db)
    return await service.list_categories(include_inactive=False)


@router.get(
    "",
    response_model=list[SkillPublic],
    summary="Search canonical skills catalog",
)
async def list_skills(
    db: Annotated[AsyncSession, Depends(get_db)],
    q: str | None = Query(default=None, max_length=100),
    category: str | None = Query(default=None, max_length=64),
    category_id: uuid.UUID | None = Query(default=None),
) -> list[SkillPublic]:
    service = SkillService(db)
    return await service.list_skills(q=q, category=category, category_id=category_id)
