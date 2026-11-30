"""User profile schemas including Phase 3 onboarding, preferences & public profile."""
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.schemas.skill import UserSkillPublic

LearningFormat = Literal[
    "one_on_one",
    "group_study",
    "project_based",
    "async_review",
    "flexible",
]
ProfileVisibility = Literal["public", "campus_only", "private"]


class UserPublic(BaseModel):
    """Authenticated user's own full profile (includes private email for owner only)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    username: str
    full_name: str
    avatar_url: str | None = None
    role: str
    college_id: uuid.UUID | None = None
    college_name: str | None = None
    degree: str | None = None
    branch: str | None = None
    current_academic_year: int | None = None
    graduation_year: int | None = None
    city: str | None = None
    state: str | None = None
    preferred_language: str = "English"
    bio: str | None = None
    learning_goals: str | None = None
    preferred_learning_format: LearningFormat = "one_on_one"
    weekly_availability_hours: int = 4
    availability_notes: str | None = None
    profile_visibility: ProfileVisibility = "public"
    is_active: bool = True
    email_verified: bool
    college_verified: bool
    onboarding_completed: bool
    credit_balance: int = 10
    has_password: bool = False
    google_linked: bool = False
    skills_offered: list[UserSkillPublic] = Field(default_factory=list)
    skills_wanted: list[UserSkillPublic] = Field(default_factory=list)
    created_at: datetime


class ProfileUpdateRequest(BaseModel):
    """Student onboarding & profile management payload."""

    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    avatar_url: str | None = Field(default=None, max_length=1000)
    college_id: uuid.UUID | None = None
    college_name: str | None = Field(default=None, max_length=200)
    degree: str | None = Field(default=None, max_length=80)
    branch: str | None = Field(default=None, max_length=100)
    current_academic_year: int | None = Field(default=None, ge=1, le=6)
    graduation_year: int | None = Field(default=None, ge=2020, le=2035)
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    preferred_language: str | None = Field(default=None, min_length=2, max_length=64)
    bio: str | None = Field(default=None, max_length=1000)
    learning_goals: str | None = Field(default=None, max_length=1000)
    preferred_learning_format: LearningFormat | None = None
    weekly_availability_hours: int | None = Field(default=None, ge=0, le=60)
    availability_notes: str | None = Field(default=None, max_length=300)
    profile_visibility: ProfileVisibility | None = None
    onboarding_completed: bool | None = None

    @field_validator("avatar_url")
    @classmethod
    def validate_avatar_url(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        cleaned = value.strip()
        if not (cleaned.startswith("https://") or cleaned.startswith("http://")):
            raise ValueError("Avatar URL must use http:// or https://")
        return cleaned


class PublicStudentProfile(BaseModel):
    """Public student profile strictly omitting private contact information (email)."""

    id: uuid.UUID
    username: str
    full_name: str
    avatar_url: str | None = None
    college_id: uuid.UUID | None = None
    college_name: str | None = None
    college_verified: bool = False
    degree: str | None = None
    branch: str | None = None
    current_academic_year: int | None = None
    graduation_year: int | None = None
    city: str | None = None
    state: str | None = None
    preferred_language: str = "English"
    bio: str | None = None
    learning_goals: str | None = None
    preferred_learning_format: LearningFormat = "one_on_one"
    weekly_availability_hours: int = 4
    availability_notes: str | None = None
    profile_visibility: ProfileVisibility = "public"
    skills_offered: list[UserSkillPublic] = Field(default_factory=list)
    skills_wanted: list[UserSkillPublic] = Field(default_factory=list)
    verified_contributions_count: int = 0
    projects: list[dict] = Field(default_factory=list)
    average_rating: float | None = None
    reviews_count: int = 0
    achievements: list[str] = Field(default_factory=list)
    created_at: datetime
