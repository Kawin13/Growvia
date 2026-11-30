"""Schemas for Quick Help, Learning Requests, Audit Trail, Notifications, and Content Reports."""
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.skill import SkillProficiency, SkillPublic
from app.schemas.user import LearningFormat

QuickHelpStatus = Literal["open", "in_progress", "closed", "cancelled", "expired"]
QuickHelpInterestStatus = Literal["pending", "accepted", "rejected", "withdrawn"]
LearningRequestStatus = Literal[
    "pending",
    "accepted",
    "scheduled",
    "completed",
    "rejected",
    "cancelled",
    "expired",
    "disputed",
]


def _validate_optional_http_url(value: str | None, field_name: str) -> str | None:
    if value is None or not value.strip():
        return None
    cleaned = value.strip()
    if not (cleaned.startswith("https://") or cleaned.startswith("http://")):
        raise ValueError(f"{field_name} must start with http:// or https://")
    return cleaned


class PeerSummary(BaseModel):
    id: uuid.UUID
    username: str
    full_name: str
    avatar_url: str | None = None
    college_name: str | None = None
    college_verified: bool = False


class QuickHelpCreate(BaseModel):
    title: str = Field(min_length=5, max_length=180)
    description: str = Field(min_length=10, max_length=3000)
    skill_id: uuid.UUID
    difficulty_level: SkillProficiency = "intermediate"
    preferred_format: LearningFormat = "one_on_one"
    preferred_date: datetime | None = None
    availability_notes: str | None = Field(default=None, max_length=500)
    attachment_url: str | None = Field(default=None, max_length=1000)
    expires_at: datetime
    credit_cost: int = Field(default=0, ge=0, le=20)

    @field_validator("attachment_url")
    @classmethod
    def check_attachment_url(cls, value: str | None) -> str | None:
        return _validate_optional_http_url(value, "Attachment URL")


class QuickHelpUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=5, max_length=180)
    description: str | None = Field(default=None, min_length=10, max_length=3000)
    skill_id: uuid.UUID | None = None
    difficulty_level: SkillProficiency | None = None
    preferred_format: LearningFormat | None = None
    preferred_date: datetime | None = None
    availability_notes: str | None = Field(default=None, max_length=500)
    attachment_url: str | None = Field(default=None, max_length=1000)
    expires_at: datetime | None = None

    @field_validator("attachment_url")
    @classmethod
    def check_attachment_url(cls, value: str | None) -> str | None:
        return _validate_optional_http_url(value, "Attachment URL")


class QuickHelpInterestCreate(BaseModel):
    message: str = Field(min_length=5, max_length=1000)
    proposed_date: datetime | None = None


class QuickHelpInterestPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    request_id: uuid.UUID
    helper_id: uuid.UUID
    helper: PeerSummary | None = None
    message: str
    proposed_date: datetime | None = None
    status: QuickHelpInterestStatus
    created_at: datetime


class QuickHelpInterestRespond(BaseModel):
    action: Literal["accept", "reject"]


class QuickHelpPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    requester_id: uuid.UUID
    requester: PeerSummary | None = None
    skill_id: uuid.UUID
    skill: SkillPublic
    title: str
    description: str
    difficulty_level: SkillProficiency
    preferred_format: LearningFormat
    preferred_date: datetime | None = None
    availability_notes: str | None = None
    attachment_url: str | None = None
    expires_at: datetime
    status: QuickHelpStatus
    credit_cost: int = 0
    accepted_interest_id: uuid.UUID | None = None
    accepted_helper_id: uuid.UUID | None = None
    interests_count: int = 0
    interests: list[QuickHelpInterestPublic] = Field(default_factory=list)
    viewer_has_expressed_interest: bool = False
    created_at: datetime
    updated_at: datetime


class LearningRequestCreate(BaseModel):
    mentor_id: uuid.UUID
    skill_id: uuid.UUID
    title: str = Field(min_length=5, max_length=180)
    description: str = Field(min_length=10, max_length=3000)
    difficulty_level: SkillProficiency = "intermediate"
    preferred_format: LearningFormat = "one_on_one"
    preferred_date: datetime | None = None
    credit_cost: int = Field(default=1, ge=0, le=20)
    expires_at: datetime | None = None


class LearningRequestReject(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


class LearningRequestCancel(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


class LearningRequestSchedule(BaseModel):
    scheduled_start: datetime
    session_duration_minutes: int = Field(default=60, ge=15, le=240)
    meeting_link: str | None = Field(default=None, max_length=500)

    @field_validator("meeting_link")
    @classmethod
    def check_meeting_link(cls, value: str | None) -> str | None:
        return _validate_optional_http_url(value, "Meeting link")


class LearningRequestDispute(BaseModel):
    reason: str = Field(min_length=5, max_length=1000)


class LearningRequestPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    requester_id: uuid.UUID
    mentor_id: uuid.UUID
    requester: PeerSummary | None = None
    mentor: PeerSummary | None = None
    skill_id: uuid.UUID
    skill: SkillPublic
    quick_help_id: uuid.UUID | None = None
    skill_session_id: uuid.UUID | None = None
    title: str
    description: str
    difficulty_level: SkillProficiency
    preferred_format: LearningFormat
    preferred_date: datetime | None = None
    scheduled_start: datetime | None = None
    session_duration_minutes: int = 60
    meeting_link: str | None = None
    status: LearningRequestStatus
    credit_cost: int = 1
    expires_at: datetime
    learner_confirmed_completion: bool = False
    mentor_confirmed_completion: bool = False
    completion_requested_by: uuid.UUID | None = None
    rejection_reason: str | None = None
    cancellation_reason: str | None = None
    dispute_reason: str | None = None
    created_at: datetime
    updated_at: datetime


class AuditLogPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    entity_type: str
    entity_id: uuid.UUID
    actor_id: uuid.UUID | None = None
    action: str
    from_status: str | None = None
    to_status: str | None = None
    extra_metadata: dict = Field(default_factory=dict)
    created_at: datetime


class ContentReportCreate(BaseModel):
    reason: str = Field(min_length=3, max_length=120)
    details: str | None = Field(default=None, max_length=1000)


class ContentReportPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    reporter_id: uuid.UUID
    target_type: str
    target_id: uuid.UUID
    reason: str
    details: str | None = None
    status: str
    created_at: datetime


class NotificationPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    event_type: str
    title: str
    body: str
    entity_type: str | None = None
    entity_id: uuid.UUID | None = None
    is_read: bool
    read_at: datetime | None = None
    created_at: datetime


class NotificationListResponse(BaseModel):
    items: list[NotificationPublic]
    unread_count: int
    total: int
    page: int
    page_size: int = 20
