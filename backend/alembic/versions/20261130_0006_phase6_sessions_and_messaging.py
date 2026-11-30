"""Add Phase 6 session scheduling columns, conversations, messages & chat_attachments

Revision ID: 20261130_0006
Revises: 20261129_0005
Create Date: 2026-11-30 10:45:00
"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "20261130_0006"
down_revision: str | Sequence[str] | None = "20261129_0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "skill_sessions",
        sa.Column("learning_request_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column("skill_sessions", sa.Column("title", sa.Text(), nullable=True))
    op.add_column("skill_sessions", sa.Column("agenda", sa.Text(), nullable=True))
    op.add_column(
        "skill_sessions",
        sa.Column("duration_minutes", sa.SmallInteger(), server_default="60", nullable=False),
    )
    op.add_column(
        "skill_sessions",
        sa.Column("session_format", sa.String(length=24), server_default="online", nullable=False),
    )
    op.add_column("skill_sessions", sa.Column("meeting_link", sa.Text(), nullable=True))
    op.add_column("skill_sessions", sa.Column("location", sa.Text(), nullable=True))
    op.add_column(
        "skill_sessions",
        sa.Column("scheduled_end", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "skill_sessions",
        sa.Column(
            "learner_availability_confirmed",
            sa.Boolean(),
            server_default="false",
            nullable=False,
        ),
    )
    op.add_column(
        "skill_sessions",
        sa.Column(
            "mentor_availability_confirmed",
            sa.Boolean(),
            server_default="false",
            nullable=False,
        ),
    )
    op.add_column(
        "skill_sessions",
        sa.Column("learner_completed", sa.Boolean(), server_default="false", nullable=False),
    )
    op.add_column(
        "skill_sessions",
        sa.Column("mentor_completed", sa.Boolean(), server_default="false", nullable=False),
    )
    op.add_column(
        "skill_sessions",
        sa.Column("credit_cost", sa.Integer(), server_default="1", nullable=False),
    )
    op.add_column("skill_sessions", sa.Column("cancellation_reason", sa.Text(), nullable=True))
    op.add_column("skill_sessions", sa.Column("dispute_reason", sa.Text(), nullable=True))

    op.create_table(
        "conversations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("kind", sa.String(length=24), server_default="direct", nullable=False),
        sa.Column("participant_a_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("participant_b_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("last_message_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.CheckConstraint(
            "participant_a_id <> participant_b_id",
            name=op.f("ck_conversations_distinct_users"),
        ),
        sa.ForeignKeyConstraint(
            ["participant_a_id"],
            ["profiles.id"],
            name=op.f("fk_conversations_participant_a_id_profiles"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["participant_b_id"],
            ["profiles.id"],
            name=op.f("fk_conversations_participant_b_id_profiles"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["skill_sessions.id"],
            name=op.f("fk_conversations_session_id_skill_sessions"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_conversations")),
    )

    op.create_table(
        "chat_attachments",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("uploader_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("conversation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("content_type", sa.String(length=120), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("data", sa.LargeBinary(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["conversation_id"],
            ["conversations.id"],
            name=op.f("fk_chat_attachments_conversation_id_conversations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["uploader_id"],
            ["profiles.id"],
            name=op.f("fk_chat_attachments_uploader_id_profiles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_chat_attachments")),
    )

    op.create_table(
        "messages",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("conversation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sender_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("body", sa.Text(), server_default="", nullable=False),
        sa.Column("attachment_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("attachment_url", sa.Text(), nullable=True),
        sa.Column("attachment_name", sa.String(length=255), nullable=True),
        sa.Column("attachment_mime", sa.String(length=120), nullable=True),
        sa.Column("attachment_size_bytes", sa.Integer(), nullable=True),
        sa.Column("is_read", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["attachment_id"],
            ["chat_attachments.id"],
            name=op.f("fk_messages_attachment_id_chat_attachments"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["conversation_id"],
            ["conversations.id"],
            name=op.f("fk_messages_conversation_id_conversations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["sender_id"],
            ["profiles.id"],
            name=op.f("fk_messages_sender_id_profiles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_messages")),
    )


def downgrade() -> None:
    op.drop_table("messages")
    op.drop_table("chat_attachments")
    op.drop_table("conversations")
    for col in (
        "dispute_reason",
        "cancellation_reason",
        "credit_cost",
        "mentor_completed",
        "learner_completed",
        "mentor_availability_confirmed",
        "learner_availability_confirmed",
        "scheduled_end",
        "location",
        "meeting_link",
        "session_format",
        "duration_minutes",
        "agenda",
        "title",
        "learning_request_id",
    ):
        op.drop_column("skill_sessions", col)
