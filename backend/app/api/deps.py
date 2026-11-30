"""FastAPI dependencies for authentication, authorization, and database/Redis access."""
import logging
import uuid
from collections.abc import Callable
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.redis import init_redis
from app.core.security import decode_access_token
from app.core.supabase_auth import verify_supabase_access_token
from app.models.profile import Profile
from app.models.user import User
from app.repositories.profile_repository import ProfileRepository
from app.repositories.user_repository import UserRepository

logger = logging.getLogger("growvia.deps")
bearer_scheme = HTTPBearer(auto_error=False)


async def _decode_and_check_token(token: str) -> dict:
    """Decode Bearer/WebSocket token and check Redis JTI revocation."""
    settings = get_settings()
    if settings.SUPABASE_URL:
        payload = verify_supabase_access_token(token)
    else:
        payload = decode_access_token(token)

    jti = payload.get("jti") or payload.get("session_id")
    if jti:
        try:
            redis = await init_redis()
            if await redis.exists(f"revoked_jti:{jti}"):
                raise UnauthorizedError("Access token has been revoked.")
        except UnauthorizedError:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.warning("redis_jti_check_skipped", extra={"error": str(exc)})
    return payload


async def _resolve_user_from_payload(payload: dict, db: AsyncSession) -> User | Profile:
    try:
        user_id = uuid.UUID(str(payload["sub"]))
    except ValueError as exc:
        raise UnauthorizedError("Malformed token subject.") from exc

    settings = get_settings()
    if settings.SUPABASE_URL:
        return await ProfileRepository(db).ensure_from_claims(payload)

    user = await UserRepository(db).get_by_id(user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError("User account not found or inactive.")
    return user


async def get_user_from_token_string(token: str, db: AsyncSession) -> User | Profile:
    """Authenticate a raw JWT string (used by WebSocket connections)."""
    payload = await _decode_and_check_token(token)
    return await _resolve_user_from_payload(payload, db)


async def get_token_payload(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> dict:
    """Validate Bearer JWT (Supabase JWKS in Supabase mode, local HS256 otherwise)."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("Missing Bearer authentication token.")
    return await _decode_and_check_token(credentials.credentials)


async def get_current_user(
    payload: Annotated[dict, Depends(get_token_payload)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User | Profile:
    """Resolve authenticated student profile from PostgreSQL."""
    return await _resolve_user_from_payload(payload, db)


async def get_optional_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User | Profile | None:
    """Resolve authenticated user when a valid Bearer token is provided; else None."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        return None
    try:
        payload = await get_token_payload(credentials)
        return await get_current_user(payload, db)
    except UnauthorizedError:
        return None


def require_roles(*allowed_roles: str) -> Callable[[User | Profile], User | Profile]:
    """Build RBAC dependency restricting access to specified roles."""

    def role_guard(
        current_user: Annotated[User | Profile, Depends(get_current_user)],
    ) -> User | Profile:
        if current_user.role not in allowed_roles:
            raise ForbiddenError("You do not have permission to perform this action.")
        return current_user

    return role_guard
