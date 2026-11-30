"""Add Phase 7 credit_policy_settings, credit_wallets, credit_ledger_transactions & session_disputes

Revision ID: 20261130_0007
Revises: 20261130_0006
Create Date: 2026-11-30 11:25:00
"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "20261130_0007"
down_revision: str | Sequence[str] | None = "20261130_0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "credit_policy_settings",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "default_session_duration_minutes",
            sa.SmallInteger(),
            server_default="30",
            nullable=False,
        ),
        sa.Column(
            "teach_credits_per_session", sa.Integer(), server_default="10", nullable=False
        ),
        sa.Column(
            "learn_credits_per_session", sa.Integer(), server_default="10", nullable=False
        ),
        sa.Column("starter_credits", sa.Integer(), server_default="10", nullable=False),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_credit_policy_settings")),
    )

    op.create_table(
        "credit_wallets",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("available_balance", sa.Integer(), server_default="10", nullable=False),
        sa.Column("held_balance", sa.Integer(), server_default="0", nullable=False),
        sa.Column("total_earned", sa.Integer(), server_default="0", nullable=False),
        sa.Column("total_spent", sa.Integer(), server_default="0", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("available_balance >= 0", name=op.f("ck_credit_wallets_avail_nonneg")),
        sa.CheckConstraint("held_balance >= 0", name=op.f("ck_credit_wallets_held_nonneg")),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["profiles.id"],
            name=op.f("fk_credit_wallets_user_id_profiles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_credit_wallets")),
        sa.UniqueConstraint("user_id", name=op.f("uq_credit_wallets_user_id")),
    )

    op.create_table(
        "credit_ledger_transactions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("wallet_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("counterpart_wallet_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("transaction_type", sa.String(length=32), nullable=False),
        sa.Column("amount", sa.Integer(), nullable=False),
        sa.Column("balance_delta", sa.Integer(), nullable=False),
        sa.Column("held_delta", sa.Integer(), server_default="0", nullable=False),
        sa.Column("balance_after", sa.Integer(), nullable=False),
        sa.Column("held_after", sa.Integer(), nullable=False),
        sa.Column("reference_session_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("reference_request_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("status", sa.String(length=24), server_default="completed", nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("idempotency_key", sa.String(length=160), nullable=False),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("amount > 0", name=op.f("ck_credit_ledger_transactions_pos_amount")),
        sa.ForeignKeyConstraint(
            ["counterpart_wallet_id"],
            ["credit_wallets.id"],
            name=op.f("fk_credit_ledger_transactions_counterpart_wallet_id_credit_wallets"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["reference_request_id"],
            ["learning_requests.id"],
            name=op.f("fk_credit_ledger_transactions_reference_request_id_learning_requests"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["reference_session_id"],
            ["skill_sessions.id"],
            name=op.f("fk_credit_ledger_transactions_reference_session_id_skill_sessions"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["wallet_id"],
            ["credit_wallets.id"],
            name=op.f("fk_credit_ledger_transactions_wallet_id_credit_wallets"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_credit_ledger_transactions")),
        sa.UniqueConstraint(
            "idempotency_key", name=op.f("uq_credit_ledger_transactions_idempotency_key")
        ),
    )

    op.create_table(
        "session_disputes",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("learning_request_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("opened_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("against_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=40), server_default="open", nullable=False),
        sa.Column("resolution_note", sa.Text(), nullable=True),
        sa.Column("resolved_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["against_user_id"],
            ["profiles.id"],
            name=op.f("fk_session_disputes_against_user_id_profiles"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["learning_request_id"],
            ["learning_requests.id"],
            name=op.f("fk_session_disputes_learning_request_id_learning_requests"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["opened_by"],
            ["profiles.id"],
            name=op.f("fk_session_disputes_opened_by_profiles"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["skill_sessions.id"],
            name=op.f("fk_session_disputes_session_id_skill_sessions"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_session_disputes")),
    )


def downgrade() -> None:
    op.drop_table("session_disputes")
    op.drop_table("credit_ledger_transactions")
    op.drop_table("credit_wallets")
    op.drop_table("credit_policy_settings")
