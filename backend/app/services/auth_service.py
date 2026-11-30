"""Authentication service: credentials, verification, reset, sessions & Google OAuth."""
import json
import logging
import re
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import (
    BadRequestError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
    UnauthorizedError,
)
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.models.auth_token import AuthToken, AuthTokenPurpose
from app.models.oauth_account import OAuthAccount
from app.models.profile import Profile
from app.models.refresh_token import RefreshToken
from app.models.user import User, UserRole
from app.repositories.auth_token_repository import AuthTokenRepository
from app.repositories.oauth_account_repository import OAuthAccountRepository
from app.repositories.refresh_token_repository import RefreshTokenRepository
from app.repositories.skill_repository import SkillRepository
from app.repositories.user_repository import UserRepository
from app.schemas.auth import (
    AuthTokenResponse,
    ChangePasswordRequest,
    GoogleLinkConfirmRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    SessionInfo,
)
from app.schemas.skill import UserSkillPublic
from app.schemas.user import ProfileUpdateRequest, UserPublic
from app.services.email_service import EmailService
from app.services.google_oauth_service import GoogleIdentity, GoogleOAuthService
from app.services.profile_service import ProfileService

logger = logging.getLogger("growvia.auth")


def _ensure_utc(dt: datetime) -> datetime:
    """Normalize naive datetimes (e.g., SQLite test engine) to UTC."""
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


class AuthService:
    """Handles account lifecycle, tokens, sessions, verification, reset & OAuth linking."""

    def __init__(
        self,
        session: AsyncSession,
        redis: Redis | None = None,
        email_service: EmailService | None = None,
        google_oauth: GoogleOAuthService | None = None,
    ) -> None:
        self.session = session
        self.redis = redis
        self.users = UserRepository(session)
        self.refresh_tokens = RefreshTokenRepository(session)
        self.oauth_accounts = OAuthAccountRepository(session)
        self.auth_tokens = AuthTokenRepository(session)
        self.skill_repo = SkillRepository(session)
        self.profile_service = ProfileService(session)
        self.email_service = email_service or EmailService()
        self.google_oauth = google_oauth or GoogleOAuthService()
        self.settings = get_settings()

    async def _load_skill_lists(
        self, user_id: uuid.UUID
    ) -> tuple[list[UserSkillPublic], list[UserSkillPublic]]:
        rows = await self.skill_repo.list_user_skills(user_id)
        offered = [UserSkillPublic.model_validate(s) for s in rows if s.direction == "teach"]
        wanted = [UserSkillPublic.model_validate(s) for s in rows if s.direction == "learn"]
        return offered, wanted

    async def serialize_user(self, user: User) -> UserPublic:
        linked = await self.oauth_accounts.list_by_user(user.id)
        google_linked = any(acc.provider == "google" for acc in linked)
        offered, wanted = await self._load_skill_lists(user.id)
        base = UserPublic.model_validate(user)
        return base.model_copy(
            update={
                "has_password": bool(user.password_hash),
                "google_linked": google_linked,
                "skills_offered": offered,
                "skills_wanted": wanted,
            }
        )

    async def serialize_profile(
        self, profile: Profile, claims: dict | None = None
    ) -> UserPublic:
        """Serialize Supabase-backed Profile with provider flags and declared skills."""
        app_meta = (claims or {}).get("app_metadata") or {}
        providers = set(app_meta.get("providers") or [])
        if app_meta.get("provider"):
            providers.add(app_meta["provider"])
        offered, wanted = await self._load_skill_lists(profile.id)
        base = UserPublic.model_validate(profile)
        return base.model_copy(
            update={
                "is_active": True,
                "has_password": "email" in providers,
                "google_linked": "google" in providers,
                "skills_offered": offered,
                "skills_wanted": wanted,
            }
        )

    async def register(
        self,
        payload: RegisterRequest,
        user_agent: str | None = None,
        ip_address: str | None = None,
    ) -> tuple[AuthTokenResponse, str]:
        """Create a new student account, send verification email, and issue session tokens."""
        if await self.users.get_by_email(payload.email) is not None:
            raise ConflictError("An account with this email already exists.")
        if await self.users.get_by_username(payload.username) is not None:
            raise ConflictError("This username is already taken.")

        user = User(
            email=payload.email,
            username=payload.username,
            full_name=payload.full_name,
            password_hash=hash_password(payload.password),
            role=UserRole.STUDENT.value,
            college_name=payload.college_name.strip() if payload.college_name else None,
            graduation_year=payload.graduation_year,
            email_verified=False,
        )
        await self.users.create(user)

        raw_verify_token = await self._create_auth_token(
            user_id=user.id,
            purpose=AuthTokenPurpose.EMAIL_VERIFICATION,
            ttl=timedelta(hours=self.settings.EMAIL_VERIFICATION_EXPIRE_HOURS),
        )

        auth_response, raw_refresh = await self._issue_session_tokens(
            user=user,
            family_id=uuid.uuid4(),
            user_agent=user_agent,
            ip_address=ip_address,
        )
        await self.session.commit()

        await self.email_service.send_verification_email(
            to_email=user.email,
            full_name=user.full_name,
            token=raw_verify_token,
        )
        logger.info("user_registered", extra={"user_id": str(user.id)})
        return auth_response, raw_refresh

    async def login(
        self,
        payload: LoginRequest,
        user_agent: str | None = None,
        ip_address: str | None = None,
    ) -> tuple[AuthTokenResponse, str]:
        """Authenticate email + password and issue access + rotating refresh tokens."""
        user = await self.users.get_by_email(payload.email)
        if user is None or not user.password_hash:
            raise UnauthorizedError("Invalid email or password.")
        if not verify_password(payload.password, user.password_hash):
            raise UnauthorizedError("Invalid email or password.")
        if not user.is_active:
            raise ForbiddenError("This account has been deactivated.")

        auth_response, raw_refresh = await self._issue_session_tokens(
            user=user,
            family_id=uuid.uuid4(),
            user_agent=user_agent,
            ip_address=ip_address,
        )
        await self.session.commit()
        logger.info("user_logged_in", extra={"user_id": str(user.id)})
        return auth_response, raw_refresh

    async def verify_email(self, raw_token: str) -> UserPublic:
        """Consume a single-use verification token and mark email_verified=True."""
        token_record = await self._consume_auth_token(
            raw_token=raw_token,
            purpose=AuthTokenPurpose.EMAIL_VERIFICATION,
        )
        user = await self.users.get_by_id(token_record.user_id)
        if user is None or not user.is_active:
            raise UnauthorizedError("Account unavailable.")

        user.email_verified = True
        await self.auth_tokens.invalidate_unused_for_user(
            user.id, AuthTokenPurpose.EMAIL_VERIFICATION.value
        )
        await self.session.commit()
        await self.session.refresh(user)
        logger.info("email_verified", extra={"user_id": str(user.id)})
        return await self.serialize_user(user)

    async def resend_verification(
        self, email: str | None = None, current_user: User | None = None
    ) -> None:
        """Issue a fresh email verification token without leaking account existence."""
        target = current_user
        if target is None and email:
            target = await self.users.get_by_email(email)

        if target is None or not target.is_active or target.email_verified:
            return

        await self.auth_tokens.invalidate_unused_for_user(
            target.id, AuthTokenPurpose.EMAIL_VERIFICATION.value
        )
        raw_token = await self._create_auth_token(
            user_id=target.id,
            purpose=AuthTokenPurpose.EMAIL_VERIFICATION,
            ttl=timedelta(hours=self.settings.EMAIL_VERIFICATION_EXPIRE_HOURS),
        )
        await self.session.commit()
        await self.email_service.send_verification_email(
            to_email=target.email,
            full_name=target.full_name,
            token=raw_token,
        )

    async def forgot_password(self, email: str) -> None:
        """Generate a single-use password reset token if user exists (anti-enumeration)."""
        user = await self.users.get_by_email(email)
        if user is None or not user.is_active:
            return

        await self.auth_tokens.invalidate_unused_for_user(
            user.id, AuthTokenPurpose.PASSWORD_RESET.value
        )
        raw_token = await self._create_auth_token(
            user_id=user.id,
            purpose=AuthTokenPurpose.PASSWORD_RESET,
            ttl=timedelta(minutes=self.settings.PASSWORD_RESET_EXPIRE_MINUTES),
        )
        await self.session.commit()
        await self.email_service.send_password_reset_email(
            to_email=user.email,
            full_name=user.full_name,
            token=raw_token,
        )
        logger.info("password_reset_requested", extra={"user_id": str(user.id)})

    async def reset_password(self, payload: ResetPasswordRequest) -> None:
        """Verify reset token, update Argon2id hash, and revoke all existing sessions."""
        token_record = await self._consume_auth_token(
            raw_token=payload.token,
            purpose=AuthTokenPurpose.PASSWORD_RESET,
        )
        user = await self.users.get_by_id(token_record.user_id)
        if user is None or not user.is_active:
            raise UnauthorizedError("Account unavailable.")

        user.password_hash = hash_password(payload.new_password)
        await self.auth_tokens.invalidate_unused_for_user(
            user.id, AuthTokenPurpose.PASSWORD_RESET.value
        )
        await self.refresh_tokens.revoke_all_for_user(user.id)
        await self.session.commit()
        logger.info("password_reset_completed", extra={"user_id": str(user.id)})

    async def change_password(self, user: User, payload: ChangePasswordRequest) -> None:
        """Set or update password for authenticated user (verifying current if present)."""
        if user.password_hash and (
            not payload.current_password
            or not verify_password(payload.current_password, user.password_hash)
        ):
            raise UnauthorizedError("Current password is incorrect.")
        user.password_hash = hash_password(payload.new_password)
        await self.session.commit()

    async def handle_google_callback(
        self,
        code: str,
        state: str,
        user_agent: str | None = None,
        ip_address: str | None = None,
    ) -> dict:
        """Complete Google OIDC code exchange, ID token verification, and secure account linking."""
        state_data = await self.google_oauth.consume_state(state)
        token_data = await self.google_oauth.exchange_code_for_tokens(
            code=code,
            code_verifier=state_data["code_verifier"],
        )
        id_token = token_data.get("id_token")
        if not id_token:
            raise UnauthorizedError("Google did not return an ID token.")

        identity: GoogleIdentity = self.google_oauth.verify_id_token(
            id_token=id_token,
            expected_nonce=state_data["nonce"],
        )
        if not identity.email_verified:
            raise ForbiddenError("Google account email must be verified before signing in.")

        link_user_id_raw = state_data.get("link_user_id")
        existing_oauth = await self.oauth_accounts.get_by_provider_subject("google", identity.sub)

        if link_user_id_raw:
            link_user_id = uuid.UUID(link_user_id_raw)
            if existing_oauth is not None and existing_oauth.user_id != link_user_id:
                raise ConflictError("This Google account is already linked to another user.")
            target_user = await self.users.get_by_id(link_user_id)
            if target_user is None or not target_user.is_active:
                raise UnauthorizedError("Target account unavailable.")
            if existing_oauth is None:
                await self.oauth_accounts.create(
                    OAuthAccount(
                        user_id=target_user.id,
                        provider="google",
                        provider_user_id=identity.sub,
                        provider_email=identity.email,
                    )
                )
            if not target_user.avatar_url and identity.picture:
                target_user.avatar_url = identity.picture
            await self.session.commit()
            return {"status": "linked", "user": target_user}

        if existing_oauth is not None:
            user = await self.users.get_by_id(existing_oauth.user_id)
            if user is None or not user.is_active:
                raise ForbiddenError("This account has been deactivated.")
            if not user.avatar_url and identity.picture:
                user.avatar_url = identity.picture
            auth_response, raw_refresh = await self._issue_session_tokens(
                user=user,
                family_id=uuid.uuid4(),
                user_agent=user_agent,
                ip_address=ip_address,
            )
            await self.session.commit()
            return {
                "status": "authenticated",
                "is_new_user": False,
                "auth": auth_response,
                "refresh_token": raw_refresh,
            }

        existing_user = await self.users.get_by_email(identity.email)
        if existing_user is not None:
            if not existing_user.is_active:
                raise ForbiddenError("This account has been deactivated.")
            if not existing_user.email_verified:
                # Prevent pre-hijacking takeover: require password confirmation to link.
                link_token = await self._create_auth_token(
                    user_id=existing_user.id,
                    purpose=AuthTokenPurpose.GOOGLE_LINK_CONFIRM,
                    ttl=timedelta(minutes=10),
                    metadata={
                        "provider": "google",
                        "sub": identity.sub,
                        "email": identity.email,
                        "picture": identity.picture,
                    },
                )
                await self.session.commit()
                return {
                    "status": "link_confirmation_required",
                    "link_token": link_token,
                }

            await self.oauth_accounts.create(
                OAuthAccount(
                    user_id=existing_user.id,
                    provider="google",
                    provider_user_id=identity.sub,
                    provider_email=identity.email,
                )
            )
            if not existing_user.avatar_url and identity.picture:
                existing_user.avatar_url = identity.picture
            auth_response, raw_refresh = await self._issue_session_tokens(
                user=existing_user,
                family_id=uuid.uuid4(),
                user_agent=user_agent,
                ip_address=ip_address,
            )
            await self.session.commit()
            return {
                "status": "authenticated",
                "is_new_user": False,
                "auth": auth_response,
                "refresh_token": raw_refresh,
            }

        username = await self._generate_unique_username(identity.name, identity.email)
        new_user = User(
            email=identity.email,
            username=username,
            full_name=identity.name[:120],
            password_hash=None,
            avatar_url=identity.picture,
            role=UserRole.STUDENT.value,
            email_verified=True,
            onboarding_completed=False,
        )
        await self.users.create(new_user)
        await self.oauth_accounts.create(
            OAuthAccount(
                user_id=new_user.id,
                provider="google",
                provider_user_id=identity.sub,
                provider_email=identity.email,
            )
        )
        auth_response, raw_refresh = await self._issue_session_tokens(
            user=new_user,
            family_id=uuid.uuid4(),
            user_agent=user_agent,
            ip_address=ip_address,
        )
        await self.session.commit()
        logger.info("user_registered_google", extra={"user_id": str(new_user.id)})
        return {
            "status": "authenticated",
            "is_new_user": True,
            "auth": auth_response,
            "refresh_token": raw_refresh,
        }

    async def confirm_google_link(
        self,
        payload: GoogleLinkConfirmRequest,
        user_agent: str | None = None,
        ip_address: str | None = None,
    ) -> tuple[AuthTokenResponse, str]:
        """Confirm ownership of an unverified password account before linking Google."""
        token_record = await self._consume_auth_token(
            raw_token=payload.link_token,
            purpose=AuthTokenPurpose.GOOGLE_LINK_CONFIRM,
        )
        user = await self.users.get_by_id(token_record.user_id)
        if user is None or not user.password_hash or not user.is_active:
            raise UnauthorizedError("Unable to verify account ownership.")
        if not verify_password(payload.password, user.password_hash):
            raise UnauthorizedError("Invalid password.")

        meta = json.loads(token_record.metadata_json or "{}")
        existing_oauth = await self.oauth_accounts.get_by_provider_subject("google", meta["sub"])
        if existing_oauth is not None and existing_oauth.user_id != user.id:
            raise ConflictError("Google account is already linked elsewhere.")

        if existing_oauth is None:
            await self.oauth_accounts.create(
                OAuthAccount(
                    user_id=user.id,
                    provider="google",
                    provider_user_id=meta["sub"],
                    provider_email=meta["email"],
                )
            )
        user.email_verified = True
        if not user.avatar_url and meta.get("picture"):
            user.avatar_url = meta["picture"]

        auth_response, raw_refresh = await self._issue_session_tokens(
            user=user,
            family_id=uuid.uuid4(),
            user_agent=user_agent,
            ip_address=ip_address,
        )
        await self.session.commit()
        return auth_response, raw_refresh

    async def unlink_google(self, user: User) -> UserPublic:
        """Disconnect Google login only when a password credential exists."""
        if not user.password_hash:
            raise BadRequestError(
                "Set a password before unlinking Google so you do not lose account access."
            )
        deleted = await self.oauth_accounts.delete_by_user_and_provider(user.id, "google")
        if deleted == 0:
            raise NotFoundError("Google account is not linked.")
        await self.session.commit()
        return await self.serialize_user(user)

    async def refresh(
        self,
        raw_refresh_token: str | None,
        user_agent: str | None = None,
        ip_address: str | None = None,
    ) -> tuple[AuthTokenResponse, str]:
        """Rotate refresh token; revoke entire family on token reuse."""
        if not raw_refresh_token:
            raise UnauthorizedError("Refresh token missing.")

        stored = await self.refresh_tokens.get_by_hash(hash_token(raw_refresh_token))
        if stored is None:
            raise UnauthorizedError("Invalid refresh token.")

        now = datetime.now(UTC)
        if stored.revoked_at is not None:
            await self.refresh_tokens.revoke_family(stored.token_family_id)
            await self.session.commit()
            logger.warning(
                "refresh_token_reuse_detected",
                extra={"user_id": str(stored.user_id), "family_id": str(stored.token_family_id)},
            )
            raise UnauthorizedError("Refresh token has been revoked. Please sign in again.")

        if _ensure_utc(stored.expires_at) <= now:
            await self.refresh_tokens.mark_revoked(stored.id)
            await self.session.commit()
            raise UnauthorizedError("Refresh token expired.")

        user = await self.users.get_by_id(stored.user_id)
        if user is None or not user.is_active:
            await self.refresh_tokens.revoke_family(stored.token_family_id)
            await self.session.commit()
            raise UnauthorizedError("Account unavailable.")

        new_raw_refresh = generate_refresh_token()
        new_record = RefreshToken(
            id=uuid.uuid4(),
            user_id=user.id,
            token_family_id=stored.token_family_id,
            token_hash=hash_token(new_raw_refresh),
            expires_at=now + timedelta(days=self.settings.REFRESH_TOKEN_EXPIRE_DAYS),
            user_agent=(user_agent or "")[:255] or None,
            ip_address=ip_address,
        )
        await self.refresh_tokens.create(new_record)
        await self.refresh_tokens.mark_revoked(stored.id, replaced_by_id=new_record.id)
        await self.session.commit()

        access_token, _ = create_access_token(user.id, user.role)
        response = AuthTokenResponse(
            access_token=access_token,
            expires_in=self.settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            user=await self.serialize_user(user),
        )
        return response, new_raw_refresh

    async def logout(
        self,
        raw_refresh_token: str | None,
        access_jti: str | None = None,
        access_exp: int | None = None,
    ) -> None:
        """Revoke refresh token family and deny current access token JTI in Redis."""
        if raw_refresh_token:
            stored = await self.refresh_tokens.get_by_hash(hash_token(raw_refresh_token))
            if stored is not None:
                await self.refresh_tokens.revoke_family(stored.token_family_id)
                await self.session.commit()

        if access_jti and self.redis is not None:
            ttl = self.settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
            if access_exp is not None:
                remaining = int(access_exp - datetime.now(UTC).timestamp())
                ttl = max(remaining, 1)
            try:
                await self.redis.setex(f"revoked_jti:{access_jti}", ttl, "1")
            except Exception as exc:  # noqa: BLE001
                logger.warning("redis_jti_revocation_failed", extra={"error": str(exc)})

    async def list_sessions(
        self, user: User, current_refresh_token: str | None
    ) -> list[SessionInfo]:
        """List active refresh sessions for the user."""
        current_hash = hash_token(current_refresh_token) if current_refresh_token else None
        rows = await self.refresh_tokens.list_active_for_user(user.id)
        return [
            SessionInfo(
                id=row.id,
                user_agent=row.user_agent,
                ip_address=row.ip_address,
                created_at=row.created_at,
                expires_at=row.expires_at,
                is_current=(current_hash == row.token_hash),
            )
            for row in rows
        ]

    async def revoke_session(self, user: User, session_id: uuid.UUID) -> None:
        """Revoke one active session owned by current user."""
        record = await self.refresh_tokens.get_by_id_and_user(session_id, user.id)
        if record is None:
            raise NotFoundError("Session not found.")
        await self.refresh_tokens.revoke_family(record.token_family_id)
        await self.session.commit()

    async def revoke_other_sessions(
        self, user: User, current_refresh_token: str | None
    ) -> int:
        """Revoke all active sessions except the current device's token family."""
        current_family_id: uuid.UUID | None = None
        if current_refresh_token:
            current = await self.refresh_tokens.get_by_hash(hash_token(current_refresh_token))
            if current is not None and current.user_id == user.id:
                current_family_id = current.token_family_id
        count = await self.refresh_tokens.revoke_all_for_user(
            user.id, exclude_family_id=current_family_id
        )
        await self.session.commit()
        return count

    async def update_profile(
        self, user: User, payload: ProfileUpdateRequest
    ) -> UserPublic:
        """Update student profile and onboarding status."""
        await self.profile_service.update_target_profile(user, payload)
        await self.session.commit()
        await self.session.refresh(user)
        return await self.serialize_user(user)

    async def update_supabase_profile(
        self, profile: Profile, payload: ProfileUpdateRequest, claims: dict | None = None
    ) -> UserPublic:
        """Update Supabase-backed student profile and onboarding status."""
        await self.profile_service.update_target_profile(profile, payload)
        await self.session.commit()
        await self.session.refresh(profile)
        return await self.serialize_profile(profile, claims)

    async def _issue_session_tokens(
        self,
        user: User,
        family_id: uuid.UUID,
        user_agent: str | None,
        ip_address: str | None,
    ) -> tuple[AuthTokenResponse, str]:
        now = datetime.now(UTC)
        raw_refresh = generate_refresh_token()
        refresh_record = RefreshToken(
            id=uuid.uuid4(),
            user_id=user.id,
            token_family_id=family_id,
            token_hash=hash_token(raw_refresh),
            expires_at=now + timedelta(days=self.settings.REFRESH_TOKEN_EXPIRE_DAYS),
            user_agent=(user_agent or "")[:255] or None,
            ip_address=ip_address,
        )
        await self.refresh_tokens.create(refresh_record)

        access_token, _ = create_access_token(user.id, user.role)
        response = AuthTokenResponse(
            access_token=access_token,
            expires_in=self.settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            user=await self.serialize_user(user),
        )
        return response, raw_refresh

    async def _create_auth_token(
        self,
        user_id: uuid.UUID,
        purpose: AuthTokenPurpose,
        ttl: timedelta,
        metadata: dict | None = None,
    ) -> str:
        raw_token = secrets.token_urlsafe(32)
        record = AuthToken(
            user_id=user_id,
            purpose=purpose.value,
            token_hash=hash_token(raw_token),
            metadata_json=json.dumps(metadata) if metadata else None,
            expires_at=datetime.now(UTC) + ttl,
        )
        await self.auth_tokens.create(record)
        return raw_token

    async def _consume_auth_token(
        self, raw_token: str, purpose: AuthTokenPurpose
    ) -> AuthToken:
        record = await self.auth_tokens.get_by_hash_and_purpose(
            hash_token(raw_token), purpose.value
        )
        if record is None or record.used_at is not None:
            raise BadRequestError("Invalid or already used token.")
        if _ensure_utc(record.expires_at) <= datetime.now(UTC):
            raise BadRequestError("Token has expired. Please request a new one.")
        await self.auth_tokens.mark_used(record.id)
        return record

    async def _generate_unique_username(self, name: str, email: str) -> str:
        seed = re.sub(r"[^a-z0-9_]", "_", name.lower() or email.split("@")[0].lower())
        seed = re.sub(r"_+", "_", seed).strip("_")[:28] or "student"
        if len(seed) < 3:
            seed = f"user_{seed}"

        candidate = seed
        while await self.users.get_by_username(candidate) is not None:
            suffix = secrets.token_hex(3)
            candidate = f"{seed[:33]}_{suffix}"
        return candidate
