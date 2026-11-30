"""Add Phase 10 skill_challenges, challenge_submissions & notification_preferences

Revision ID: 20261130_0010
Revises: 20261130_0009
Create Date: 2026-11-30 19:10:00
"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "20261130_0010"
down_revision: str | Sequence[str] | None = "20261130_0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "skill_challenges",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("difficulty", sa.String(length=24), server_default="beginner", nullable=False),
        sa.Column("instructions", sa.Text(), nullable=False),
        sa.Column(
            "evaluation_type", sa.String(length=24), server_default="objective", nullable=False
        ),
        sa.Column(
            "objective_options",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=True,
        ),
        sa.Column("objective_answer", sa.Text(), nullable=True),
        sa.Column("credit_reward", sa.Integer(), server_default="5", nullable=False),
        sa.Column("status", sa.String(length=24), server_default="draft", nullable=False),
        sa.Column("available_from", sa.DateTime(timezone=True), nullable=True),
        sa.Column("available_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_skill_challenges")),
    )
    op.create_index(
        "ix_skill_challenges_status_cat",
        "skill_challenges",
        ["status", "category"],
    )

    op.create_table(
        "challenge_submissions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("challenge_id", sa.Uuid(), nullable=False),
        sa.Column("student_id", sa.Uuid(), nullable=False),
        sa.Column("answer_text", sa.Text(), nullable=True),
        sa.Column("attachment_url", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=24), server_default="pending_review", nullable=False),
        sa.Column("score", sa.SmallInteger(), nullable=True),
        sa.Column("reviewer_id", sa.Uuid(), nullable=True),
        sa.Column("reviewer_feedback", sa.Text(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("credits_awarded", sa.Integer(), server_default="0", nullable=False),
        sa.Column("ledger_transaction_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["challenge_id"],
            ["skill_challenges.id"],
            name=op.f("fk_challenge_submissions_challenge_id_skill_challenges"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_challenge_submissions")),
        sa.UniqueConstraint(
            "challenge_id",
            "student_id",
            name="uq_challenge_submissions_challenge_student",
        ),
    )
    op.create_index(
        "ix_challenge_submissions_student",
        "challenge_submissions",
        ["student_id", "created_at"],
    )

    op.create_table(
        "notification_preferences",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("in_app_messages", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("in_app_sessions", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("in_app_requests", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("in_app_challenges", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("in_app_credits", sa.Boolean(), server_default="true", nullable=False),
        sa.Column(
            "email_notifications_enabled", sa.Boolean(), server_default="false", nullable=False
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_notification_preferences")),
    )


def downgrade() -> None:
    op.drop_table("notification_preferences")
    op.drop_index("ix_challenge_submissions_student", table_name="challenge_submissions")
    op.drop_table("challenge_submissions")
    op.drop_index("ix_skill_challenges_status_cat", table_name="skill_challenges")
    op.drop_table("skill_challenges")
