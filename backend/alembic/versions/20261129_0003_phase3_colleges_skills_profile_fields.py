"""Add Phase 3 colleges, college_requests, skills, user_skills, and extended profile columns

Revision ID: 20261129_0003
Revises: 20261129_0002
Create Date: 2026-11-29 21:20:00
"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "20261129_0003"
down_revision: str | Sequence[str] | None = "20261129_0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "colleges",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("short_name", sa.String(length=100), nullable=True),
        sa.Column("city", sa.String(length=100), nullable=False),
        sa.Column("state", sa.String(length=100), nullable=False),
        sa.Column(
            "institution_type", sa.String(length=32), server_default="university", nullable=False
        ),
        sa.Column(
            "verification_status", sa.String(length=32), server_default="verified", nullable=False
        ),
        sa.Column("verified_domains", postgresql.ARRAY(sa.String()), nullable=False),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_colleges")),
    )
    op.create_table(
        "skills",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("slug", sa.String(length=80), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_skills")),
        sa.UniqueConstraint("name", name=op.f("uq_skills_name")),
        sa.UniqueConstraint("slug", name=op.f("uq_skills_slug")),
    )
    op.add_column("users", sa.Column("college_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("users", sa.Column("current_academic_year", sa.SmallInteger(), nullable=True))
    op.add_column("users", sa.Column("city", sa.String(length=100), nullable=True))
    op.add_column("users", sa.Column("state", sa.String(length=100), nullable=True))
    op.add_column(
        "users",
        sa.Column(
            "preferred_language", sa.String(length=64), server_default="English", nullable=False
        ),
    )
    op.add_column("users", sa.Column("learning_goals", sa.Text(), nullable=True))
    op.add_column(
        "users",
        sa.Column(
            "preferred_learning_format",
            sa.String(length=32),
            server_default="one_on_one",
            nullable=False,
        ),
    )
    op.add_column(
        "users",
        sa.Column(
            "weekly_availability_hours", sa.SmallInteger(), server_default="4", nullable=False
        ),
    )
    op.add_column("users", sa.Column("availability_notes", sa.Text(), nullable=True))
    op.add_column(
        "users",
        sa.Column(
            "profile_visibility", sa.String(length=32), server_default="public", nullable=False
        ),
    )


def downgrade() -> None:
    op.drop_column("users", "profile_visibility")
    op.drop_column("users", "availability_notes")
    op.drop_column("users", "weekly_availability_hours")
    op.drop_column("users", "preferred_learning_format")
    op.drop_column("users", "learning_goals")
    op.drop_column("users", "preferred_language")
    op.drop_column("users", "state")
    op.drop_column("users", "city")
    op.drop_column("users", "current_academic_year")
    op.drop_column("users", "college_id")
    op.drop_table("skills")
    op.drop_table("colleges")
