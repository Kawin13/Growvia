"""Public student profile discovery endpoints (protecting private contact data)."""
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_optional_current_user
from app.core.config import get_settings
from app.core.database import get_db
from app.models.profile import Profile
from app.models.user import User
from app.schemas.user import PublicStudentProfile
from app.services.profile_service import ProfileService

router = APIRouter(prefix="/profiles", tags=["Profiles"])


@router.get(
    "/{username}",
    response_model=PublicStudentProfile,
    summary="Get a student's public profile respecting visibility settings",
)
async def get_public_profile(
    username: str,
    viewer: Annotated[User | Profile | None, Depends(get_optional_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PublicStudentProfile:
    settings = get_settings()
    service = ProfileService(db)
    return await service.get_public_profile(
        username=username,
        viewer=viewer,
        use_supabase_profiles=bool(settings.SUPABASE_URL),
    )
