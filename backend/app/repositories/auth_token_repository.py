"""Single-use hashed AuthToken repository."""
import uuid
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.auth_token import AuthToken


class AuthTokenRepository:
    """Manages email verification, password reset, and OAuth link tokens."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, token: AuthToken) -> AuthToken:
        self.session.add(token)
        await self.session.flush()
        return token

    async def get_by_hash_and_purpose(self, token_hash: str, purpose: str) -> AuthToken | None:
        stmt = select(AuthToken).where(
            AuthToken.token_hash == token_hash,
            AuthToken.purpose == purpose,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def mark_used(self, token_id: uuid.UUID) -> None:
        stmt = (
            update(AuthToken)
            .where(AuthToken.id == token_id, AuthToken.used_at.is_(None))
            .values(used_at=datetime.now(UTC))
        )
        await self.session.execute(stmt)

    async def invalidate_unused_for_user(self, user_id: uuid.UUID, purpose: str) -> None:
        stmt = (
            update(AuthToken)
            .where(
                AuthToken.user_id == user_id,
                AuthToken.purpose == purpose,
                AuthToken.used_at.is_(None),
            )
            .values(used_at=datetime.now(UTC))
        )
        await self.session.execute(stmt)
