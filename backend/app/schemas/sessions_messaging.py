"""Pydantic schemas for Phase 6 Learning Sessions & Real-Time Messaging."""
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.requests import PeerSummary, _validate_optional_http_url
from app.schemas.skill import SkillPublic

SessionFormat = Literal["online", "in_person"]
SessionStatus = Literal[
    "requested",
    "scheduled",
    "confirmed",
    "completed",
    "cancelled",
    "disputed",
]
ConversationKind = Literal["direct", "session"]


class SessionCreate(BaseModel):
    mentor_id: uuid.UUID
    skill_id: uuid.UUID | None = None
    learning_request_id: uuid.UUID | None = None
    title: str = Field(min_length=4, max_length=180)
    agenda: str = Field(min_length=5, max_length=2000)
    scheduled_start: datetime
    duration_minutes: int = Field(default=60, ge=15, le=240)
    session_format: SessionFormat = "online"
    meeting_link: str | None = Field(default=None, max_length=500)
    location: str | None = Field(default=None, max_length=300)
    credit_cost: int = Field(default=1, ge=0, le=20)

    @field_validator("meeting_link")
    @classmethod
    def check_meeting_link(cls, value: str | None) -> str | None:
        return _validate_optional_http_url(value, "Meeting link")


class SessionReschedule(BaseModel):
    scheduled_start: datetime
    duration_minutes: int = Field(default=60, ge=15, le=240)
    session_format: SessionFormat | None = None
    meeting_link: str | None = Field(default=None, max_length=500)
    location: str | None = Field(default=None, max_length=300)
    agenda: str | None = Field(default=None, min_length=5, max_length=2000)

    @field_validator("meeting_link")
    @classmethod
    def check_meeting_link(cls, value: str | None) -> str | None:
        return _validate_optional_http_url(value, "Meeting link")


class SessionReasonPayload(BaseModel):
    reason: str | None = Field(default=None, max_length=1000)


class SessionDisputePayload(BaseModel):
    reason: str = Field(min_length=5, max_length=1000)


class SessionReviewCreate(BaseModel):
    rating: int = Field(ge=1, le=5)
    teaching_quality: int | None = Field(default=None, ge=1, le=5)
    communication: int | None = Field(default=None, ge=1, le=5)
    reliability: int | None = Field(default=None, ge=1, le=5)
    comment: str | None = Field(default=None, max_length=1500)


class SessionReviewPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    session_id: uuid.UUID
    reviewer_id: uuid.UUID
    reviewee_id: uuid.UUID
    rating: int
    teaching_quality: int
    communication: int
    reliability: int
    comment: str | None = None
    created_at: datetime


class LearningSessionPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    mentor_id: uuid.UUID
    learner_id: uuid.UUID
    mentor: PeerSummary | None = None
    learner: PeerSummary | None = None
    skill_id: uuid.UUID | None = None
    skill: SkillPublic | None = None
    learning_request_id: uuid.UUID | None = None
    title: str | None = None
    agenda: str | None = None
    duration_minutes: int = 60
    session_format: SessionFormat = "online"
    meeting_link: str | None = None
    location: str | None = None
    status: SessionStatus
    scheduled_start: datetime | None = None
    scheduled_end: datetime | None = None
    completed_at: datetime | None = None
    learner_availability_confirmed: bool = False
    mentor_availability_confirmed: bool = False
    learner_completed: bool = False
    mentor_completed: bool = False
    credit_cost: int = 1
    cancellation_reason: str | None = None
    dispute_reason: str | None = None
    conversation_id: uuid.UUID | None = None
    created_at: datetime
    updated_at: datetime


class ConversationCreate(BaseModel):
    peer_id: uuid.UUID
    kind: ConversationKind = "direct"
    session_id: uuid.UUID | None = None


class ChatAttachmentPublic(BaseModel):
    id: uuid.UUID
    filename: str
    content_type: str
    size_bytes: int
    attachment_url: str


class MessageCreate(BaseModel):
    body: str = Field(default="", max_length=4000)
    attachment_id: uuid.UUID | None = None


class MessagePublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    conversation_id: uuid.UUID
    sender_id: uuid.UUID
    sender: PeerSummary | None = None
    body: str
    attachment_id: uuid.UUID | None = None
    attachment_url: str | None = None
    attachment_name: str | None = None
    attachment_mime: str | None = None
    attachment_size_bytes: int | None = None
    is_read: bool
    read_at: datetime | None = None
    created_at: datetime


class ConversationPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kind: ConversationKind
    participant_a_id: uuid.UUID
    participant_b_id: uuid.UUID
    peer: PeerSummary | None = None
    session_id: uuid.UUID | None = None
    last_message_at: datetime | None = None
    last_message_preview: str | None = None
    unread_count: int = 0
    created_at: datetime


class AdminAlertCreate(BaseModel):
    target_user_id: uuid.UUID
    title: str = Field(min_length=3, max_length=180)
    body: str = Field(min_length=5, max_length=1000)
