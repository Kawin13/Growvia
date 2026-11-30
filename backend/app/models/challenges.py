"""Phase 10 Skill Challenges, Submissions & Notification Preferences ORM models."""
import uuid
from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin, utc_now


class SkillChallenge(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Admin-managed skill challenge across core Growvia domains."""

    __tablename__ = "skill_challenges"

    title: Mapped[str] = mapped_column(String(180), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    difficulty: Mapped[str] = mapped_column(
        String(24), nullable=False, default="beginner", server_default="beginner"
    )
    instructions: Mapped[str] = mapped_column(Text, nullable=False)
    evaluation_type: Mapped[str] = mapped_column(
        String(24), nullable=False, default="objective", server_default="objective"
    )
    objective_options: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    objective_answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    credit_reward: Mapped[int] = mapped_column(
        Integer, nullable=False, default=5, server_default="5"
    )
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="draft", server_default="draft", index=True
    )
    available_from: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    available_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)


class ChallengeSubmission(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Student attempt & evaluation record for a skill challenge (at most 1 per student)."""

    __tablename__ = "challenge_submissions"
    __table_args__ = (
        UniqueConstraint(
            "challenge_id",
            "student_id",
            name="uq_challenge_submissions_challenge_student",
        ),
    )

    challenge_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("skill_challenges.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    answer_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    attachment_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default="pending_review",
        server_default="pending_review",
    )
    score: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    reviewer_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    reviewer_feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    credits_awarded: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    ledger_transaction_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True
    )

    challenge = relationship("SkillChallenge", lazy="joined")


class NotificationPreference(Base):
    """Student-configurable notification channels and category toggles."""

    __tablename__ = "notification_preferences"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("profiles.id", ondelete="CASCADE"),
        primary_key=True,
    )
    in_app_messages: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    in_app_sessions: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    in_app_requests: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    in_app_challenges: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    in_app_credits: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    email_notifications_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=func.now(),
        onupdate=utc_now,
    )
