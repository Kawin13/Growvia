"""Authentication, verification, password reset, OAuth, and session schemas."""
import re
import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.user import UserPublic

USERNAME_RE = re.compile(r"^[a-z0-9_]{3,40}$")


class RegisterRequest(BaseModel):
    """Registration payload validated before account creation."""

    full_name: str = Field(min_length=2, max_length=120)
    username: str = Field(min_length=3, max_length=40)
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)
    college_name: str | None = Field(default=None, max_length=200)
    graduation_year: int | None = Field(default=None, ge=2020, le=2035)

    @field_validator("username")
    @classmethod
    def validate_username(cls, value: str) -> str:
        normalized = value.strip().lower()
        if not USERNAME_RE.match(normalized):
            raise ValueError(
                "Username must be 3-40 characters using lowercase letters, numbers, or underscores."
            )
        return normalized

    @field_validator("full_name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 2:
            raise ValueError("Full name must contain at least 2 characters.")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class LoginRequest(BaseModel):
    """Credentials login payload."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class AuthTokenResponse(BaseModel):
    """Response returned on login, register, and token refresh."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserPublic


class VerifyEmailRequest(BaseModel):
    token: str = Field(min_length=16, max_length=256)


class ResendVerificationRequest(BaseModel):
    email: EmailStr | None = None

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr | None) -> str | None:
        return str(value).strip().lower() if value else None


class ForgotPasswordRequest(BaseModel):
    email: EmailStr

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=16, max_length=256)
    new_password: str = Field(min_length=10, max_length=128)


class ChangePasswordRequest(BaseModel):
    current_password: str | None = Field(default=None, max_length=128)
    new_password: str = Field(min_length=10, max_length=128)


class GoogleLinkConfirmRequest(BaseModel):
    link_token: str = Field(min_length=16, max_length=256)
    password: str = Field(min_length=1, max_length=128)


class GoogleLinkUrlResponse(BaseModel):
    authorization_url: str


class SessionInfo(BaseModel):
    id: uuid.UUID
    user_agent: str | None = None
    ip_address: str | None = None
    created_at: datetime
    expires_at: datetime
    is_current: bool = False
