"""Add Phase 5 quick_help_requests, learning_requests, audit logs, notifications & reports

Revision ID: 20261129_0005
Revises: 20261129_0004
Create Date: 2026-11-29 21:45:00
"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "20261129_0005"
down_revision: str | Sequence[str] | None = "20261129_0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "profiles",
        sa.Column("credit_balance", sa.Integer(), server_default="10", nullable=False),
    )
    op.add_column(
        "users",
        sa.Column("credit_balance", sa.Integer(), server_default="10", nullable=False),
    )

    op.create_table(
        "quick_help_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("requester_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("skill_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column(
            "difficulty_level",
            sa.String(length=16),
            server_default="intermediate",
            nullable=False,
        ),
        sa.Column(
            "preferred_format",
            sa.String(length=32),
            server_default="one_on_one",
            nullable=False,
        ),
        sa.Column("preferred_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("availability_notes", sa.Text(), nullable=True),
        sa.Column("attachment_url", sa.Text(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(length=24), server_default="open", nullable=False),
        sa.Column("credit_cost", sa.Integer(), server_default="0", nullable=False),
        sa.Column("accepted_interest_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("accepted_helper_id", postgresql.UUID(as_uuid=True), nullable=True),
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
            ["accepted_helper_id"],
            ["profiles.id"],
            name=op.f("fk_quick_help_requests_accepted_helper_id_profiles"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["requester_id"],
            ["profiles.id"],
            name=op.f("fk_quick_help_requests_requester_id_profiles"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["skill_id"],
            ["skills.id"],
            name=op.f("fk_quick_help_requests_skill_id_skills"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_quick_help_requests")),
    )
    op.create_index(
        "ix_quick_help_browse",
        "quick_help_requests",
        ["status", "skill_id", "difficulty_level", "expires_at"],
    )

    op.create_table(
        "quick_help_interests",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("request_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("helper_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("proposed_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=24), server_default="pending", nullable=False),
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
            ["helper_id"],
            ["profiles.id"],
            name=op.f("fk_quick_help_interests_helper_id_profiles"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["request_id"],
            ["quick_help_requests.id"],
            name=op.f("fk_quick_help_interests_request_id_quick_help_requests"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_quick_help_interests")),
        sa.UniqueConstraint("request_id", "helper_id", name="uq_quick_help_interest_pair"),
    )

    op.create_table(
        "learning_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("requester_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("mentor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("skill_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("quick_help_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("skill_session_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column(
            "difficulty_level",
            sa.String(length=16),
            server_default="intermediate",
            nullable=False,
        ),
        sa.Column(
            "preferred_format",
            sa.String(length=32),
            server_default="one_on_one",
            nullable=False,
        ),
        sa.Column("preferred_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("scheduled_start", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "session_duration_minutes",
            sa.SmallInteger(),
            server_default="60",
            nullable=False,
        ),
        sa.Column("meeting_link", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=24), server_default="pending", nullable=False),
        sa.Column("credit_cost", sa.Integer(), server_default="1", nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "learner_confirmed_completion",
            sa.Boolean(),
            server_default="false",
            nullable=False,
        ),
        sa.Column(
            "mentor_confirmed_completion",
            sa.Boolean(),
            server_default="false",
            nullable=False,
        ),
        sa.Column("completion_requested_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("cancellation_reason", sa.Text(), nullable=True),
        sa.Column("dispute_reason", sa.Text(), nullable=True),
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
        sa.CheckConstraint("requester_id <> mentor_id", name=op.f("ck_learning_requests_not_self")),
        sa.ForeignKeyConstraint(
            ["mentor_id"],
            ["profiles.id"],
            name=op.f("fk_learning_requests_mentor_id_profiles"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["quick_help_id"],
            ["quick_help_requests.id"],
            name=op.f("fk_learning_requests_quick_help_id_quick_help_requests"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["requester_id"],
            ["profiles.id"],
            name=op.f("fk_learning_requests_requester_id_profiles"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["skill_id"],
            ["skills.id"],
            name=op.f("fk_learning_requests_skill_id_skills"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["skill_session_id"],
            ["skill_sessions.id"],
            name=op.f("fk_learning_requests_skill_session_id_skill_sessions"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_learning_requests")),
    )

    op.create_table(
        "request_audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("entity_type", sa.String(length=32), nullable=False),
        sa.Column("entity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("from_status", sa.String(length=32), nullable=True),
        sa.Column("to_status", sa.String(length=32), nullable=True),
        sa.Column("metadata", sa.JSON(), server_default="{}", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_request_audit_logs")),
    )

    op.create_table(
        "notifications",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("entity_type", sa.String(length=32), nullable=True),
        sa.Column("entity_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("is_read", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["profiles.id"],
            name=op.f("fk_notifications_user_id_profiles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_notifications")),
    )

    op.create_table(
        "content_reports",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("reporter_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("target_type", sa.String(length=32), nullable=False),
        sa.Column("target_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("reason", sa.String(length=120), nullable=False),
        sa.Column("details", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=24), server_default="open", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["reporter_id"],
            ["profiles.id"],
            name=op.f("fk_content_reports_reporter_id_profiles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_content_reports")),
    )


def downgrade() -> None:
    op.drop_table("content_reports")
    op.drop_table("notifications")
    op.drop_table("request_audit_logs")
    op.drop_table("learning_requests")
    op.drop_table("quick_help_interests")
    op.drop_index("ix_quick_help_browse", table_name="quick_help_requests")
    op.drop_table("quick_help_requests")
    op.drop_column("users", "credit_balance")
    op.drop_column("profiles", "credit_balance")
