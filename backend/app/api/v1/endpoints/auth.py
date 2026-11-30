"""Authentication, verification, password reset, Google OAuth & session management routes."""
import uuid
from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Cookie, Depends, Query, Request, Response, status
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_token_payload
from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import AppException
from app.core.rate_limit import enforce_rate_limit
from app.core.redis import init_redis
from app.models.profile import Profile
from app.models.user import User
from app.schemas.auth import (
    AuthTokenResponse,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    GoogleLinkConfirmRequest,
    GoogleLinkUrlResponse,
    LoginRequest,
    RegisterRequest,
    ResendVerificationRequest,
    ResetPasswordRequest,
    SessionInfo,
    VerifyEmailRequest,
)
from app.schemas.common import MessageResponse
from app.schemas.user import UserPublic
from app.services.auth_service import AuthService
from app.services.google_oauth_service import GoogleOAuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])

OAUTH_STATE_COOKIE = "growvia_oauth_state"


def _set_refresh_cookie(response: Response, raw_refresh: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=settings.REFRESH_COOKIE_NAME,
        value=raw_refresh,
        httponly=True,
        secure=settings.REFRESH_COOKIE_SECURE,
        samesite=settings.REFRESH_COOKIE_SAMESITE,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,
        path=f"{settings.API_V1_PREFIX}/auth",
    )


def _clear_refresh_cookie(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(
        key=settings.REFRESH_COOKIE_NAME,
        path=f"{settings.API_V1_PREFIX}/auth",
    )


async def _optional_redis():
    try:
        return await init_redis()
    except Exception:  # noqa: BLE001
        return None


@router.post(
    "/register",
    response_model=AuthTokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new student account",
)
async def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AuthTokenResponse:
    settings = get_settings()
    await enforce_rate_limit(
        request,
        bucket="register",
        limit=settings.RATE_LIMIT_AUTH_SENSITIVE_PER_MINUTE,
        identifier=payload.email,
    )
    service = AuthService(db)
    auth_response, raw_refresh = await service.register(
        payload=payload,
        user_agent=request.headers.get("User-Agent"),
        ip_address=request.client.host if request.client else None,
    )
    _set_refresh_cookie(response, raw_refresh)
    return auth_response


@router.post(
    "/login",
    response_model=AuthTokenResponse,
    summary="Sign in with email and password",
)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AuthTokenResponse:
    settings = get_settings()
    await enforce_rate_limit(
        request,
        bucket="login",
        limit=settings.RATE_LIMIT_LOGIN_PER_MINUTE,
        identifier=payload.email,
    )
    service = AuthService(db)
    auth_response, raw_refresh = await service.login(
        payload=payload,
        user_agent=request.headers.get("User-Agent"),
        ip_address=request.client.host if request.client else None,
    )
    _set_refresh_cookie(response, raw_refresh)
    return auth_response


@router.post(
    "/verify-email",
    response_model=UserPublic,
    summary="Verify email address using single-use token",
)
async def verify_email(
    payload: VerifyEmailRequest,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> UserPublic:
    settings = get_settings()
    await enforce_rate_limit(
        request,
        bucket="verify_email",
        limit=settings.RATE_LIMIT_LOGIN_PER_MINUTE,
    )
    service = AuthService(db)
    return await service.verify_email(payload.token)


@router.post(
    "/verify-email/resend",
    response_model=MessageResponse,
    summary="Resend email verification link (anti-enumeration)",
)
async def resend_verification(
    payload: ResendVerificationRequest,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MessageResponse:
    settings = get_settings()
    await enforce_rate_limit(
        request,
        bucket="resend_verify",
        limit=settings.RATE_LIMIT_AUTH_SENSITIVE_PER_MINUTE,
        identifier=payload.email,
    )
    service = AuthService(db)
    await service.resend_verification(email=payload.email)
    return MessageResponse(
        message="If an unverified account exists for that email, a verification link has been sent."
    )


@router.post(
    "/forgot-password",
    response_model=MessageResponse,
    summary="Request password reset email (anti-enumeration)",
)
async def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MessageResponse:
    settings = get_settings()
    await enforce_rate_limit(
        request,
        bucket="forgot_password",
        limit=settings.RATE_LIMIT_AUTH_SENSITIVE_PER_MINUTE,
        identifier=payload.email,
    )
    service = AuthService(db)
    await service.forgot_password(payload.email)
    return MessageResponse(
        message="If an account exists for that email, a password reset link has been sent."
    )


@router.post(
    "/reset-password",
    response_model=MessageResponse,
    summary="Reset password with token and revoke existing sessions",
)
async def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MessageResponse:
    settings = get_settings()
    await enforce_rate_limit(
        request,
        bucket="reset_password",
        limit=settings.RATE_LIMIT_AUTH_SENSITIVE_PER_MINUTE,
    )
    service = AuthService(db)
    await service.reset_password(payload)
    return MessageResponse(message="Password updated successfully. Please sign in again.")


@router.post(
    "/change-password",
    response_model=MessageResponse,
    summary="Set or update password while authenticated",
)
async def change_password(
    payload: ChangePasswordRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MessageResponse:
    service = AuthService(db)
    await service.change_password(current_user, payload)
    return MessageResponse(message="Password updated successfully.")


@router.get(
    "/google/login",
    summary="Redirect to Google OAuth 2.0 / OIDC authorization page",
)
async def google_login() -> RedirectResponse:
    settings = get_settings()
    oauth = GoogleOAuthService()
    auth_url, state = await oauth.create_authorization_request()
    redirect = RedirectResponse(url=auth_url, status_code=status.HTTP_302_FOUND)
    redirect.set_cookie(
        key=OAUTH_STATE_COOKIE,
        value=state,
        httponly=True,
        secure=settings.REFRESH_COOKIE_SECURE,
        samesite="lax",
        max_age=settings.OAUTH_STATE_EXPIRE_SECONDS,
        path=f"{settings.API_V1_PREFIX}/auth/google",
    )
    return redirect


@router.post(
    "/google/link-url",
    response_model=GoogleLinkUrlResponse,
    summary="Generate Google OAuth authorization URL to link an authenticated account",
)
async def google_link_url(
    response: Response,
    current_user: Annotated[User, Depends(get_current_user)],
) -> GoogleLinkUrlResponse:
    settings = get_settings()
    oauth = GoogleOAuthService()
    auth_url, state = await oauth.create_authorization_request(link_user_id=current_user.id)
    response.set_cookie(
        key=OAUTH_STATE_COOKIE,
        value=state,
        httponly=True,
        secure=settings.REFRESH_COOKIE_SECURE,
        samesite="lax",
        max_age=settings.OAUTH_STATE_EXPIRE_SECONDS,
        path=f"{settings.API_V1_PREFIX}/auth/google",
    )
    return GoogleLinkUrlResponse(authorization_url=auth_url)


@router.get(
    "/google/callback",
    summary="Handle Google OAuth callback, validate ID token, and issue session",
)
async def google_callback(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
) -> RedirectResponse:
    settings = get_settings()
    frontend_base = settings.FRONTEND_URL.rstrip("/")

    if error or not code or not state:
        msg = (
            "Google sign-in was cancelled."
            if error == "access_denied"
            else "Google sign-in failed."
        )
        return RedirectResponse(
            url=f"{frontend_base}/sign-in?{urlencode({'oauth_error': msg})}",
            status_code=status.HTTP_302_FOUND,
        )

    state_cookie = request.cookies.get(OAUTH_STATE_COOKIE)
    if not state_cookie or state_cookie != state:
        err_qs = urlencode({"oauth_error": "Invalid OAuth CSRF state."})
        return RedirectResponse(
            url=f"{frontend_base}/sign-in?{err_qs}",
            status_code=status.HTTP_302_FOUND,
        )

    service = AuthService(db)
    try:
        outcome = await service.handle_google_callback(
            code=code,
            state=state,
            user_agent=request.headers.get("User-Agent"),
            ip_address=request.client.host if request.client else None,
        )
    except AppException as exc:
        return RedirectResponse(
            url=f"{frontend_base}/sign-in?{urlencode({'oauth_error': exc.message})}",
            status_code=status.HTTP_302_FOUND,
        )

    if outcome["status"] == "link_confirmation_required":
        redirect = RedirectResponse(
            url=f"{frontend_base}/sign-in?{urlencode({'link_token': outcome['link_token']})}",
            status_code=status.HTTP_302_FOUND,
        )
    elif outcome["status"] == "linked":
        redirect = RedirectResponse(
            url=f"{frontend_base}/sessions?google_linked=1",
            status_code=status.HTTP_302_FOUND,
        )
    else:
        next_path = (
            "/onboarding"
            if outcome["is_new_user"] or not outcome["auth"].user.onboarding_completed
            else "/dashboard"
        )
        redirect = RedirectResponse(
            url=f"{frontend_base}/auth/google/callback?{urlencode({'next': next_path})}",
            status_code=status.HTTP_302_FOUND,
        )
        _set_refresh_cookie(redirect, outcome["refresh_token"])

    redirect.delete_cookie(
        key=OAUTH_STATE_COOKIE,
        path=f"{settings.API_V1_PREFIX}/auth/google",
    )
    return redirect


@router.post(
    "/google/confirm-link",
    response_model=AuthTokenResponse,
    summary="Verify local account password to safely complete Google account linking",
)
async def confirm_google_link(
    payload: GoogleLinkConfirmRequest,
    request: Request,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AuthTokenResponse:
    service = AuthService(db)
    auth_response, raw_refresh = await service.confirm_google_link(
        payload=payload,
        user_agent=request.headers.get("User-Agent"),
        ip_address=request.client.host if request.client else None,
    )
    _set_refresh_cookie(response, raw_refresh)
    return auth_response


@router.delete(
    "/google/unlink",
    response_model=UserPublic,
    summary="Unlink Google identity from authenticated account",
)
async def unlink_google(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> UserPublic:
    service = AuthService(db)
    return await service.unlink_google(current_user)


@router.post(
    "/refresh",
    response_model=AuthTokenResponse,
    summary="Rotate refresh token and issue a fresh access token",
)
async def refresh_session(
    request: Request,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AuthTokenResponse:
    settings = get_settings()
    raw_refresh = request.cookies.get(settings.REFRESH_COOKIE_NAME)
    service = AuthService(db)
    auth_response, new_refresh = await service.refresh(
        raw_refresh_token=raw_refresh,
        user_agent=request.headers.get("User-Agent"),
        ip_address=request.client.host if request.client else None,
    )
    _set_refresh_cookie(response, new_refresh)
    return auth_response


@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="Revoke refresh family and current access token",
)
async def logout(
    request: Request,
    response: Response,
    payload: Annotated[dict, Depends(get_token_payload)],
    db: Annotated[AsyncSession, Depends(get_db)],
    _cookie: str | None = Cookie(default=None, alias="growvia_refresh_token"),
) -> MessageResponse:
    settings = get_settings()
    raw_refresh = request.cookies.get(settings.REFRESH_COOKIE_NAME) or _cookie
    redis_client = await _optional_redis()
    service = AuthService(db, redis=redis_client)
    await service.logout(
        raw_refresh_token=raw_refresh,
        access_jti=payload.get("jti"),
        access_exp=payload.get("exp"),
    )
    _clear_refresh_cookie(response)
    return MessageResponse(message="Signed out successfully.")


@router.get(
    "/me",
    response_model=UserPublic,
    summary="Get authenticated student profile",
)
async def get_me(
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    payload: Annotated[dict, Depends(get_token_payload)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> UserPublic:
    service = AuthService(db)
    if isinstance(current_user, Profile):
        return await service.serialize_profile(current_user, payload)
    return await service.serialize_user(current_user)


@router.get(
    "/sessions",
    response_model=list[SessionInfo],
    summary="List active authenticated sessions",
)
async def list_sessions(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[SessionInfo]:
    settings = get_settings()
    raw_refresh = request.cookies.get(settings.REFRESH_COOKIE_NAME)
    service = AuthService(db)
    return await service.list_sessions(current_user, raw_refresh)


@router.delete(
    "/sessions/{session_id}",
    response_model=MessageResponse,
    summary="Revoke a specific session",
)
async def revoke_session(
    session_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MessageResponse:
    service = AuthService(db)
    await service.revoke_session(current_user, session_id)
    return MessageResponse(message="Session revoked.")


@router.post(
    "/sessions/revoke-others",
    response_model=MessageResponse,
    summary="Revoke all sessions except the current device",
)
async def revoke_other_sessions(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MessageResponse:
    settings = get_settings()
    raw_refresh = request.cookies.get(settings.REFRESH_COOKIE_NAME)
    service = AuthService(db)
    revoked = await service.revoke_other_sessions(current_user, raw_refresh)
    return MessageResponse(message=f"Revoked {revoked} other session(s).")
