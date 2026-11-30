"""Pydantic schemas for Phase 9 Administration, Moderation & Audit Console."""
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.college import InstitutionType
from app.schemas.requests import PeerSummary


class AdminDashboardMetrics(BaseModel):
    """Real database-derived administrative dashboard counts."""

    total_users: int
    email_verified_users: int
    college_verified_users: int
    active_users: int
    suspended_users: int
    completed_sessions_count: int
    pending_requests_count: int
    open_disputes_count: int
    open_reports_count: int
    total_credit_transactions: int
    total_credits_circulated: int
    pending_college_requests_count: int
    viewer_role: str


class AdminStudentListItem(BaseModel):
    id: uuid.UUID
    username: str
    full_name: str
    email: str
    role: str
    college_id: uuid.UUID | None = None
    college_name: str | None = None
    city: str | None = None
    state: str | None = None
    is_active: bool
    is_suspended: bool
    email_verified: bool
    college_verified: bool
    onboarding_completed: bool
    credit_balance: int
    reports_against_count: int = 0
    created_at: datetime


class AdminStudentDetail(AdminStudentListItem):
    degree: str | None = None
    branch: str | None = None
    graduation_year: int | None = None
    bio: str | None = None
    profile_visibility: str
    completed_sessions_count: int = 0
    open_disputes_count: int = 0
    last_active_at: datetime


class AdminAccountStatusAction(BaseModel):
    reason: str = Field(min_length=5, max_length=1000)


class AdminReportPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    reporter_id: uuid.UUID
    reporter: PeerSummary | None = None
    target_type: str
    target_id: uuid.UUID
    target_summary: str | None = None
    target_owner: PeerSummary | None = None
    reason: str
    details: str | None = None
    status: str
    resolution_note: str | None = None
    reviewed_by: uuid.UUID | None = None
    reviewer: PeerSummary | None = None
    reviewed_at: datetime | None = None
    created_at: datetime


class AdminReportResolve(BaseModel):
    status: Literal["resolved", "dismissed"]
    resolution_note: str = Field(min_length=5, max_length=1000)
    suspend_target_user: bool = False


class ModerationHistoryEntry(BaseModel):
    id: uuid.UUID
    entity_type: str
    entity_id: uuid.UUID
    actor_id: uuid.UUID | None = None
    actor: PeerSummary | None = None
    action: str
    from_status: str | None = None
    to_status: str | None = None
    metadata: dict = Field(default_factory=dict)
    created_at: datetime


class AdminCollegeUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=3, max_length=255)
    short_name: str | None = Field(default=None, max_length=100)
    city: str | None = Field(default=None, min_length=2, max_length=100)
    state: str | None = Field(default=None, min_length=2, max_length=100)
    institution_type: InstitutionType | None = None
    verification_status: Literal["verified", "pending", "rejected"] | None = None


class AdminCollegeMergeRequest(BaseModel):
    source_college_id: uuid.UUID
    target_college_id: uuid.UUID
    reason: str = Field(min_length=5, max_length=500)


class AdminCollegeMergeResult(BaseModel):
    target_college_id: uuid.UUID
    removed_college_id: uuid.UUID
    reassigned_accounts: int
    message: str
