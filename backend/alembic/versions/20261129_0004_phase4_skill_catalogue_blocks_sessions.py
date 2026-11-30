"""Add Phase 4 skill_categories, user_blocks, skill_sessions, session_reviews, and discovery indexes

Revision ID: 20261129_0004
Revises: 20261129_0003
Create Date: 2026-11-29 21:30:00
"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "20261129_0004"
down_revision: str | Sequence[str] | None = "20261129_0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "skill_categories",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("slug", sa.String(length=80), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("display_order", sa.SmallInteger(), server_default="0", nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_skill_categories")),
        sa.UniqueConstraint("name", name=op.f("uq_skill_categories_name")),
        sa.UniqueConstraint("slug", name=op.f("uq_skill_categories_slug")),
    )

    op.add_column("skills", sa.Column("category_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("skills", sa.Column("description", sa.Text(), nullable=True))
    op.create_foreign_key(
        op.f("fk_skills_category_id_skill_categories"),
        "skills",
        "skill_categories",
        ["category_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.add_column(
        "users",
        sa.Column("is_suspended", sa.Boolean(), server_default="false", nullable=False),
    )
    op.add_column(
        "users",
        sa.Column(
            "last_active_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )

    op.add_column(
        "profiles",
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
    )
    op.add_column(
        "profiles",
        sa.Column("is_suspended", sa.Boolean(), server_default="false", nullable=False),
    )
    op.add_column(
        "profiles",
        sa.Column(
            "last_active_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_profiles_discover_active",
        "profiles",
        ["profile_visibility", "is_active", "is_suspended", "state", "city"],
        postgresql_where=sa.text("is_active = true AND is_suspended = false"),
    )
    op.create_index(
        "ix_user_skills_skill_dir_prof",
        "user_skills",
        ["skill_id", "direction", "proficiency", "user_id"],
    )

    op.create_table(
        "user_blocks",
        sa.Column("blocker_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("blocked_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("blocker_id <> blocked_id", name=op.f("ck_user_blocks_not_self")),
        sa.ForeignKeyConstraint(
            ["blocked_id"],
            ["profiles.id"],
            name=op.f("fk_user_blocks_blocked_id_profiles"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["blocker_id"],
            ["profiles.id"],
            name=op.f("fk_user_blocks_blocker_id_profiles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("blocker_id", "blocked_id", name=op.f("pk_user_blocks")),
    )

    op.create_table(
        "skill_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("mentor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("learner_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("skill_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("status", sa.String(length=32), server_default="requested", nullable=False),
        sa.Column("scheduled_start", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.CheckConstraint("mentor_id <> learner_id", name=op.f("ck_skill_sessions_diff_users")),
        sa.ForeignKeyConstraint(
            ["learner_id"],
            ["profiles.id"],
            name=op.f("fk_skill_sessions_learner_id_profiles"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["mentor_id"],
            ["profiles.id"],
            name=op.f("fk_skill_sessions_mentor_id_profiles"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["skill_id"],
            ["skills.id"],
            name=op.f("fk_skill_sessions_skill_id_skills"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_skill_sessions")),
    )

    op.create_table(
        "session_reviews",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("reviewer_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("reviewee_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("rating", sa.SmallInteger(), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["reviewee_id"],
            ["profiles.id"],
            name=op.f("fk_session_reviews_reviewee_id_profiles"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["reviewer_id"],
            ["profiles.id"],
            name=op.f("fk_session_reviews_reviewer_id_profiles"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["skill_sessions.id"],
            name=op.f("fk_session_reviews_session_id_skill_sessions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_session_reviews")),
    )


def downgrade() -> None:
    op.drop_table("session_reviews")
    op.drop_table("skill_sessions")
    op.drop_table("user_blocks")
    op.drop_index("ix_user_skills_skill_dir_prof", table_name="user_skills")
    op.drop_index("ix_profiles_discover_active", table_name="profiles")
    op.drop_column("profiles", "last_active_at")
    op.drop_column("profiles", "is_suspended")
    op.drop_column("profiles", "is_active")
    op.drop_column("users", "last_active_at")
    op.drop_column("users", "is_suspended")
    op.drop_constraint(op.f("fk_skills_category_id_skill_categories"), "skills", type_="foreignkey")
    op.drop_column("skills", "description")
    op.drop_column("skills", "category_id")
    op.drop_table("skill_categories")
