"""Persistence repository for Supabase-backed public.profiles."""
import re
import secrets
import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.profile import Profile
from app.models.user import UserRole


class ProfileRepository:
    """Encapsulates SQL queries for public.profiles."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, profile_id: uuid.UUID) -> Profile | None:
        stmt = select(Profile).where(Profile.id == profile_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_username(self, username: str) -> Profile | None:
        stmt = select(Profile).where(func.lower(Profile.username) == username.strip().lower())
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def ensure_from_claims(self, claims: dict) -> Profile:
        """Fetch existing profile or provision safely from verified Supabase JWT claims."""
        user_id = uuid.UUID(str(claims["sub"]))
        existing = await self.get_by_id(user_id)
        if existing is not None:
            return existing

        email = str(claims.get("email") or "").strip().lower()
        user_meta = claims.get("user_metadata") or {}
        full_name = str(
            user_meta.get("full_name")
            or user_meta.get("name")
            or (email.split("@")[0] if email else "Student")
        ).strip()[:120]

        raw_un = str(
            user_meta.get("username") or (email.split("@")[0] if email else "student")
        ).lower()
        seed = re.sub(r"[^a-z0-9_]", "_", raw_un)
        seed = re.sub(r"_+", "_", seed).strip("_")[:28] or "student"
        if len(seed) < 3:
            seed = f"student_{user_id.hex[:6]}"
        candidate = seed
        while await self.get_by_username(candidate) is not None:
            candidate = f"{seed[:31]}_{secrets.token_hex(3)}"

        # Never trust user_metadata for role; only read app_metadata or default to student.
        app_meta = claims.get("app_metadata") or {}
        role_val = str(app_meta.get("role") or UserRole.STUDENT.value)
        if role_val not in {r.value for r in UserRole}:
            role_val = UserRole.STUDENT.value

        profile = Profile(
            id=user_id,
            email=email,
            username=candidate,
            full_name=full_name,
            avatar_url=user_meta.get("avatar_url") or user_meta.get("picture"),
            role=role_val,
            college_name=user_meta.get("college_name"),
            email_verified=bool(
                user_meta.get("email_verified") or claims.get("email_confirmed_at")
            ),
        )
        self.session.add(profile)
        await self.session.commit()
        await self.session.refresh(profile)
        return profile

    async def count_stats(self) -> dict[str, int]:
        total_stmt = select(func.count()).select_from(Profile)
        verified_stmt = (
            select(func.count()).select_from(Profile).where(Profile.email_verified.is_(True))
        )
        total = int((await self.session.execute(total_stmt)).scalar_one())
        verified = int((await self.session.execute(verified_stmt)).scalar_one())
        return {"total_users": total, "email_verified_users": verified}
