"""User persistence repository."""
import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User


class UserRepository:
    """Encapsulates SQL queries for User entities."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, user_id: uuid.UUID) -> User | None:
        stmt = select(User).where(User.id == user_id, User.deleted_at.is_(None))
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_email(self, email: str) -> User | None:
        stmt = select(User).where(
            func.lower(User.email) == email.strip().lower(),
            User.deleted_at.is_(None),
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_username(self, username: str) -> User | None:
        stmt = select(User).where(
            func.lower(User.username) == username.strip().lower(),
            User.deleted_at.is_(None),
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create(self, user: User) -> User:
        self.session.add(user)
        await self.session.flush()
        await self.session.refresh(user)
        return user

    async def count_stats(self) -> dict[str, int]:
        total_stmt = select(func.count()).select_from(User).where(User.deleted_at.is_(None))
        verified_stmt = (
            select(func.count())
            .select_from(User)
            .where(User.deleted_at.is_(None), User.email_verified.is_(True))
        )
        total = int((await self.session.execute(total_stmt)).scalar_one())
        verified = int((await self.session.execute(verified_stmt)).scalar_one())
        return {"total_users": total, "email_verified_users": verified}
