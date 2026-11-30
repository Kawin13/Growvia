"""Peer discovery, rule-based matching, and user block schemas."""
import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.skill import UserSkillPublic
from app.schemas.user import LearningFormat


class DiscoverStudentCard(BaseModel):
    """Public student discovery card strictly excluding private email/contact data."""

    id: uuid.UUID
    username: str
    full_name: str
    avatar_url: str | None = None
    college_id: uuid.UUID | None = None
    college_name: str | None = None
    college_verified: bool = False
    degree: str | None = None
    branch: str | None = None
    graduation_year: int | None = None
    city: str | None = None
    state: str | None = None
    preferred_language: str = "English"
    preferred_learning_format: LearningFormat = "one_on_one"
    weekly_availability_hours: int = 4
    availability_notes: str | None = None
    skills_offered: list[UserSkillPublic] = Field(default_factory=list)
    skills_wanted: list[UserSkillPublic] = Field(default_factory=list)
    completed_sessions_count: int = 0
    average_rating: float | None = None
    reviews_count: int = 0
    match_score: int | None = None
    match_reasons: list[str] = Field(default_factory=list)
    last_active_at: datetime


class BlockedUserInfo(BaseModel):
    blocked_id: uuid.UUID
    username: str | None = None
    full_name: str | None = None
    created_at: datetime
