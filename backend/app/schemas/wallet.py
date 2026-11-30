"""Pydantic schemas for Credit Wallet, Double-Entry Ledger, Policy & Dispute Resolution."""
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.requests import PeerSummary

LedgerTxType = Literal[
    "starter_grant",
    "hold",
    "hold_release",
    "settlement_debit",
    "settlement_credit",
    "dispute_freeze",
    "dispute_refund",
    "dispute_payout",
    "admin_adjustment",
]
LedgerTxStatus = Literal["pending", "completed", "released", "frozen", "reversed"]
DisputeStatus = Literal[
    "open",
    "under_review",
    "resolved_refund_learner",
    "resolved_release_mentor",
    "resolved_split",
    "dismissed",
]


class CreditPolicyPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    default_session_duration_minutes: int
    teach_credits_per_session: int
    learn_credits_per_session: int
    starter_credits: int
    updated_at: datetime


class CreditPolicyUpdate(BaseModel):
    default_session_duration_minutes: int | None = Field(default=None, ge=15, le=240)
    teach_credits_per_session: int | None = Field(default=None, ge=1, le=500)
    learn_credits_per_session: int | None = Field(default=None, ge=1, le=500)
    starter_credits: int | None = Field(default=None, ge=0, le=500)


class CreditWalletPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    available_balance: int
    held_balance: int
    total_earned: int
    total_spent: int
    pending_transactions_count: int = 0
    created_at: datetime
    updated_at: datetime


class CreditLedgerTransactionPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    wallet_id: uuid.UUID
    counterpart_wallet_id: uuid.UUID | None = None
    transaction_type: str
    amount: int
    balance_delta: int
    held_delta: int
    balance_after: int
    held_after: int
    reference_session_id: uuid.UUID | None = None
    reference_request_id: uuid.UUID | None = None
    status: str
    description: str
    reason: str | None = None
    idempotency_key: str
    actor_id: uuid.UUID | None = None
    created_at: datetime
    completed_at: datetime | None = None


class AdminWalletAdjustmentCreate(BaseModel):
    user_id: uuid.UUID
    delta: int = Field(ge=-500, le=500)
    reason: str = Field(min_length=5, max_length=500)
    idempotency_key: str | None = Field(default=None, min_length=4, max_length=120)


class SessionDisputePublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    session_id: uuid.UUID | None = None
    learning_request_id: uuid.UUID | None = None
    opened_by: uuid.UUID
    against_user_id: uuid.UUID
    opener: PeerSummary | None = None
    against_user: PeerSummary | None = None
    reason: str
    status: str
    resolution_note: str | None = None
    resolved_by: uuid.UUID | None = None
    resolved_at: datetime | None = None
    created_at: datetime


class SessionDisputeResolve(BaseModel):
    outcome: Literal["refund_learner", "release_to_mentor", "split", "dismiss"]
    resolution_note: str = Field(min_length=5, max_length=1000)
