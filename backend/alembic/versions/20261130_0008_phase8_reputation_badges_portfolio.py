"""Add Phase 8 multi-dimensional session_reviews, badge_definitions, user_badges & portfolio_items

Revision ID: 20261130_0008
Revises: 20261130_0007
Create Date: 2026-11-30 17:30:00
"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "20261130_0008"
down_revision: str | Sequence[str] | None = "20261130_0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "session_reviews",
        sa.Column("teaching_quality", sa.SmallInteger(), server_default="5", nullable=False),
    )
    op.add_column(
        "session_reviews",
        sa.Column("communication", sa.SmallInteger(), server_default="5", nullable=False),
    )
    op.add_column(
        "session_reviews",
        sa.Column("reliability", sa.SmallInteger(), server_default="5", nullable=False),
    )
    op.create_unique_constraint(
        "uq_session_reviews_session_reviewer",
        "session_reviews",
        ["session_id", "reviewer_id"],
    )

    op.create_table(
        "badge_definitions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("slug", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("criteria_summary", sa.Text(), nullable=False),
        sa.Column("tier", sa.String(length=24), server_default="standard", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_badge_definitions")),
        sa.UniqueConstraint("name", name=op.f("uq_badge_definitions_name")),
        sa.UniqueConstraint("slug", name=op.f("uq_badge_definitions_slug")),
    )

    op.create_table(
        "user_badges",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("badge_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "awarded_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("evidence", sa.JSON(), server_default="{}", nullable=False),
        sa.ForeignKeyConstraint(
            ["badge_id"],
            ["badge_definitions.id"],
            name=op.f("fk_user_badges_badge_id_badge_definitions"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["profiles.id"],
            name=op.f("fk_user_badges_user_id_profiles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_badges")),
        sa.UniqueConstraint("user_id", "badge_id", name="uq_user_badges_user_badge"),
    )

    op.create_table(
        "portfolio_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("item_type", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("organization_or_issuer", sa.String(length=160), nullable=True),
        sa.Column("external_url", sa.Text(), nullable=True),
        sa.Column("skill_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("achieved_at", sa.Date(), nullable=True),
        sa.Column("is_public", sa.Boolean(), server_default="true", nullable=False),
        sa.Column(
            "verification_status",
            sa.String(length=32),
            server_default="self_reported",
            nullable=False,
        ),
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
            ["skill_id"],
            ["skills.id"],
            name=op.f("fk_portfolio_items_skill_id_skills"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["profiles.id"],
            name=op.f("fk_portfolio_items_user_id_profiles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_portfolio_items")),
    )


def downgrade() -> None:
    op.drop_table("portfolio_items")
    op.drop_table("user_badges")
    op.drop_table("badge_definitions")
    op.drop_constraint("uq_session_reviews_session_reviewer", "session_reviews", type_="unique")
    op.drop_column("session_reviews", "reliability")
    op.drop_column("session_reviews", "communication")
    op.drop_column("session_reviews", "teaching_quality")
