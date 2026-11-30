"""Phase 7 Credit Wallet, Double-Entry Ledger, Configurable Policy & Dispute ORM models."""
import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    SmallInteger,
    String,
    Text,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin, utc_now


class CreditPolicySettings(UUIDPrimaryKeyMixin, Base):
    """Admin-configurable non-monetary skill credit policy settings."""

    __tablename__ = "credit_policy_settings"

    default_session_duration_minutes: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=30, server_default="30"
    )
    teach_credits_per_session: Mapped[int] = mapped_column(
        Integer, nullable=False, default=10, server_default="10"
    )
    learn_credits_per_session: Mapped[int] = mapped_column(
        Integer, nullable=False, default=10, server_default="10"
    )
    starter_credits: Mapped[int] = mapped_column(
        Integer, nullable=False, default=10, server_default="10"
    )
    updated_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=func.now(),
    )


class CreditWallet(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Per-student non-monetary skill credit wallet."""

    __tablename__ = "credit_wallets"
    __table_args__ = (
        CheckConstraint("available_balance >= 0", name="avail_nonneg"),
        CheckConstraint("held_balance >= 0", name="held_nonneg"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("profiles.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    available_balance: Mapped[int] = mapped_column(
        Integer, nullable=False, default=10, server_default="10"
    )
    held_balance: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    total_earned: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    total_spent: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )


class CreditLedgerTransaction(UUIDPrimaryKeyMixin, Base):
    """Immutable auditable ledger entry for holds, releases, settlements, disputes & admin ops."""

    __tablename__ = "credit_ledger_transactions"
    __table_args__ = (CheckConstraint("amount > 0", name="pos_amount"),)

    wallet_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("credit_wallets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    counterpart_wallet_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("credit_wallets.id", ondelete="SET NULL"),
        nullable=True,
    )
    transaction_type: Mapped[str] = mapped_column(String(32), nullable=False)
    amount: Mapped[int] = mapped_column(Integer, nullable=False)
    balance_delta: Mapped[int] = mapped_column(Integer, nullable=False)
    held_delta: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    balance_after: Mapped[int] = mapped_column(Integer, nullable=False)
    held_after: Mapped[int] = mapped_column(Integer, nullable=False)
    reference_session_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("skill_sessions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    reference_request_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("learning_requests.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="completed", server_default="completed"
    )
    description: Mapped[str] = mapped_column(Text, nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    idempotency_key: Mapped[str] = mapped_column(String(160), nullable=False, unique=True)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=func.now(),
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class SessionDispute(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Moderator-resolvable dispute record freezing credit settlement."""

    __tablename__ = "session_disputes"

    session_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("skill_sessions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    learning_request_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("learning_requests.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    opened_by: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("profiles.id", ondelete="CASCADE"),
        nullable=False,
    )
    against_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("profiles.id", ondelete="CASCADE"),
        nullable=False,
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(40), nullable=False, default="open", server_default="open", index=True
    )
    resolution_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
