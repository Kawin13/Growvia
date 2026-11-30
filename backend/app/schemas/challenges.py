"""Pydantic schemas for Phase 10 Skill Challenges, Daily Dashboard & Notification Preferences."""
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.discovery import DiscoverStudentCard
from app.schemas.requests import (
    LearningRequestPublic,
    PeerSummary,
    QuickHelpPublic,
    _validate_optional_http_url,
)
from app.schemas.sessions_messaging import ConversationPublic, LearningSessionPublic
from app.schemas.wallet import CreditLedgerTransactionPublic

ChallengeCategory = Literal[
    "programming",
    "sql",
    "aptitude",
    "communication",
    "ui_ux",
    "ai_data_science",
    "problem_solving",
]
ChallengeDifficulty = Literal["beginner", "intermediate", "advanced"]
ChallengeEvaluationType = Literal["objective", "subjective"]
ChallengeStatus = Literal["draft", "published", "archived"]
SubmissionStatus = Literal["pending_review", "passed", "needs_revision"]


class SkillChallengeCreate(BaseModel):
    title: str = Field(min_length=4, max_length=180)
    category: ChallengeCategory
    difficulty: ChallengeDifficulty = "beginner"
    instructions: str = Field(min_length=10, max_length=6000)
    evaluation_type: ChallengeEvaluationType = "objective"
    objective_options: list[str] | None = Field(default=None, max_length=8)
    objective_answer: str | None = Field(default=None, max_length=500)
    credit_reward: int = Field(default=5, ge=0, le=50)
    status: ChallengeStatus = "published"
    available_from: datetime | None = None
    available_until: datetime | None = None

    @model_validator(mode="after")
    def validate_objective(self) -> "SkillChallengeCreate":
        if (
            self.evaluation_type == "objective"
            and (not self.objective_answer or not self.objective_answer.strip())
        ):
            raise ValueError("Objective challenges require a canonical answer key.")
        return self


class SkillChallengeUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=4, max_length=180)
    category: ChallengeCategory | None = None
    difficulty: ChallengeDifficulty | None = None
    instructions: str | None = Field(default=None, min_length=10, max_length=6000)
    objective_options: list[str] | None = None
    objective_answer: str | None = Field(default=None, max_length=500)
    credit_reward: int | None = Field(default=None, ge=0, le=50)
    status: ChallengeStatus | None = None
    available_from: datetime | None = None
    available_until: datetime | None = None


class ChallengeSubmissionCreate(BaseModel):
    answer_text: str | None = Field(default=None, max_length=5000)
    attachment_url: str | None = Field(default=None, max_length=1000)

    @field_validator("attachment_url")
    @classmethod
    def check_attachment(cls, value: str | None) -> str | None:
        return _validate_optional_http_url(value, "Attachment URL")

    @model_validator(mode="after")
    def require_payload(self) -> "ChallengeSubmissionCreate":
        has_text = bool(self.answer_text and self.answer_text.strip())
        has_url = bool(self.attachment_url and self.attachment_url.strip())
        if not has_text and not has_url:
            raise ValueError("Provide either an answer or an attachment URL.")
        return self


class ChallengeSubmissionReview(BaseModel):
    status: Literal["passed", "needs_revision"]
    score: int = Field(ge=0, le=100)
    feedback: str = Field(min_length=3, max_length=2000)


class ChallengeSubmissionPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    challenge_id: uuid.UUID
    challenge_title: str | None = None
    challenge_category: str | None = None
    student_id: uuid.UUID
    student: PeerSummary | None = None
    answer_text: str | None = None
    attachment_url: str | None = None
    status: SubmissionStatus
    score: int | None = None
    reviewer_id: uuid.UUID | None = None
    reviewer_feedback: str | None = None
    reviewed_at: datetime | None = None
    credits_awarded: int
    ledger_transaction_id: uuid.UUID | None = None
    created_at: datetime
    updated_at: datetime


class SkillChallengePublic(BaseModel):
    """Student-facing challenge DTO — strictly excludes objective_answer key."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    category: ChallengeCategory
    difficulty: ChallengeDifficulty
    instructions: str
    evaluation_type: ChallengeEvaluationType
    objective_options: list[str] | None = None
    credit_reward: int
    status: ChallengeStatus
    available_from: datetime | None = None
    available_until: datetime | None = None
    my_submission: ChallengeSubmissionPublic | None = None
    created_at: datetime


class SkillChallengeAdminPublic(SkillChallengePublic):
    objective_answer: str | None = None
    submissions_count: int = 0
    pending_reviews_count: int = 0


class DailyActivityEntry(BaseModel):
    id: str
    kind: str
    title: str
    detail: str | None = None
    created_at: datetime


class DailyDashboardResponse(BaseModel):
    """Actual backend-derived daily engagement hub — zero fabricated streaks or activity."""

    credit_balance: int
    held_balance: int
    unread_messages_count: int
    unread_notifications_count: int
    relevant_quick_help: list[QuickHelpPublic] = Field(default_factory=list)
    incoming_learning_requests: list[LearningRequestPublic] = Field(default_factory=list)
    suggested_students: list[DiscoverStudentCard] = Field(default_factory=list)
    pending_sessions: list[LearningSessionPublic] = Field(default_factory=list)
    recent_conversations: list[ConversationPublic] = Field(default_factory=list)
    available_challenges: list[SkillChallengePublic] = Field(default_factory=list)
    recent_transactions: list[CreditLedgerTransactionPublic] = Field(default_factory=list)
    recent_activity: list[DailyActivityEntry] = Field(default_factory=list)


class NotificationPreferencePublic(BaseModel):
    in_app_messages: bool = True
    in_app_sessions: bool = True
    in_app_requests: bool = True
    in_app_challenges: bool = True
    in_app_credits: bool = True
    email_notifications_enabled: bool = False
    email_provider_configured: bool = False


class NotificationPreferenceUpdate(BaseModel):
    in_app_messages: bool | None = None
    in_app_sessions: bool | None = None
    in_app_requests: bool | None = None
    in_app_challenges: bool | None = None
    in_app_credits: bool | None = None
    email_notifications_enabled: bool | None = None
