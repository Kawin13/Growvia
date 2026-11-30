"""Pydantic schemas for Phase 8 Reputation, Multi-Dimensional Reviews, Badges & Portfolio."""
import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.requests import PeerSummary, _validate_optional_http_url
from app.schemas.skill import SkillPublic, UserSkillPublic

PortfolioItemType = Literal[
    "project",
    "certification",
    "achievement",
    "learning_milestone",
    "completed_challenge",
]


class BadgeDefinitionPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slug: str
    name: str
    description: str
    criteria_summary: str
    tier: str


class UserBadgePublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    badge: BadgeDefinitionPublic
    awarded_at: datetime
    evidence: dict = Field(default_factory=dict)


class ReputationSummaryPublic(BaseModel):
    user_id: uuid.UUID
    reputation_score: float
    completed_sessions_count: int
    teaching_contributions_count: int
    learning_sessions_count: int
    cancelled_or_disputed_count: int
    reliability_rate: float | None = None
    reviews_count: int
    average_overall_rating: float | None = None
    average_teaching_quality: float | None = None
    average_communication: float | None = None
    average_reliability: float | None = None
    verified_achievements_count: int
    earned_badges_count: int
    badges: list[UserBadgePublic] = Field(default_factory=list)


class SessionReviewDetailedPublic(BaseModel):
    id: uuid.UUID
    session_id: uuid.UUID
    reviewer: PeerSummary | None = None
    rating: int
    teaching_quality: int
    communication: int
    reliability: int
    comment: str | None = None
    created_at: datetime


class VerifiedContributionPublic(BaseModel):
    session_id: uuid.UUID
    title: str
    skill_name: str | None = None
    duration_minutes: int
    completed_at: datetime
    learner_name: str | None = None


class PortfolioItemCreate(BaseModel):
    item_type: PortfolioItemType
    title: str = Field(min_length=3, max_length=180)
    description: str = Field(min_length=5, max_length=2500)
    organization_or_issuer: str | None = Field(default=None, max_length=160)
    external_url: str | None = Field(default=None, max_length=1000)
    skill_id: uuid.UUID | None = None
    achieved_at: date | None = None
    is_public: bool = True

    @field_validator("external_url")
    @classmethod
    def check_external_url(cls, value: str | None) -> str | None:
        return _validate_optional_http_url(value, "External URL")


class PortfolioItemUpdate(BaseModel):
    item_type: PortfolioItemType | None = None
    title: str | None = Field(default=None, min_length=3, max_length=180)
    description: str | None = Field(default=None, min_length=5, max_length=2500)
    organization_or_issuer: str | None = Field(default=None, max_length=160)
    external_url: str | None = Field(default=None, max_length=1000)
    skill_id: uuid.UUID | None = None
    achieved_at: date | None = None
    is_public: bool | None = None

    @field_validator("external_url")
    @classmethod
    def check_external_url(cls, value: str | None) -> str | None:
        return _validate_optional_http_url(value, "External URL")


class PortfolioItemPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    item_type: PortfolioItemType
    title: str
    description: str
    organization_or_issuer: str | None = None
    external_url: str | None = None
    skill_id: uuid.UUID | None = None
    skill: SkillPublic | None = None
    achieved_at: date | None = None
    is_public: bool
    verification_status: str
    created_at: datetime
    updated_at: datetime


class PublicPortfolioBundle(BaseModel):
    """Privacy-safe student portfolio bundle (strictly omits email and credits)."""

    user_id: uuid.UUID
    username: str
    full_name: str
    avatar_url: str | None = None
    college_name: str | None = None
    college_verified: bool = False
    degree: str | None = None
    branch: str | None = None
    graduation_year: int | None = None
    city: str | None = None
    state: str | None = None
    bio: str | None = None
    profile_visibility: str
    share_path: str
    skills_offered: list[UserSkillPublic] = Field(default_factory=list)
    skills_wanted: list[UserSkillPublic] = Field(default_factory=list)
    reputation: ReputationSummaryPublic
    verified_contributions: list[VerifiedContributionPublic] = Field(default_factory=list)
    reviews: list[SessionReviewDetailedPublic] = Field(default_factory=list)
    items: list[PortfolioItemPublic] = Field(default_factory=list)
