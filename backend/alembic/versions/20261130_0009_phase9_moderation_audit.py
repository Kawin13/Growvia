"""Add Phase 9 moderation resolution fields and audit indexes

Revision ID: 20261130_0009
Revises: 20261130_0008
Create Date: 2026-11-30 17:55:00
"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20261130_0009"
down_revision: str | Sequence[str] | None = "20261130_0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("content_reports", sa.Column("resolution_note", sa.Text(), nullable=True))
    op.add_column("content_reports", sa.Column("reviewed_by", sa.Uuid(), nullable=True))
    op.add_column(
        "content_reports",
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_content_reports_status_created",
        "content_reports",
        ["status", "created_at"],
    )
    op.create_index(
        "ix_request_audit_logs_entity_created",
        "request_audit_logs",
        ["entity_type", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_request_audit_logs_entity_created", table_name="request_audit_logs")
    op.drop_index("ix_content_reports_status_created", table_name="content_reports")
    op.drop_column("content_reports", "reviewed_at")
    op.drop_column("content_reports", "reviewed_by")
    op.drop_column("content_reports", "resolution_note")
