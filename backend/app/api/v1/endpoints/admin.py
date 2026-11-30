"""Role-protected administration, user governance, moderation, audit & college console."""
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_roles
from app.core.database import get_db
from app.core.exceptions import ForbiddenError
from app.models.profile import Profile
from app.models.user import User, UserRole
from app.repositories.request_repository import RequestRepository
from app.schemas.admin import (
    AdminAccountStatusAction,
    AdminCollegeMergeRequest,
    AdminCollegeMergeResult,
    AdminCollegeUpdate,
    AdminDashboardMetrics,
    AdminReportPublic,
    AdminReportResolve,
    AdminStudentDetail,
    AdminStudentListItem,
    ModerationHistoryEntry,
)
from app.schemas.college import CollegePublic
from app.schemas.common import PaginatedResponse
from app.schemas.requests import NotificationPublic
from app.schemas.sessions_messaging import AdminAlertCreate
from app.schemas.skill import (
    SkillAdminCreate,
    SkillAdminUpdate,
    SkillCategoryCreate,
    SkillCategoryPublic,
    SkillCategoryUpdate,
    SkillPublic,
)
from app.schemas.wallet import (
    AdminWalletAdjustmentCreate,
    CreditLedgerTransactionPublic,
    CreditPolicyPublic,
    CreditPolicyUpdate,
    SessionDisputePublic,
    SessionDisputeResolve,
)
from app.services.admin_service import AdminService
from app.services.skill_service import SkillService
from app.services.wallet_service import WalletService

router = APIRouter(prefix="/admin", tags=["Administration"])

AdminGuard = Annotated[
    User | Profile,
    Depends(require_roles(UserRole.ADMIN.value, UserRole.MODERATOR.value)),
]
StrictAdminGuard = Annotated[
    User | Profile,
    Depends(require_roles(UserRole.ADMIN.value)),
]


@router.get(
    "/overview",
    response_model=AdminDashboardMetrics,
    summary="Real PostgreSQL administrative dashboard overview metrics",
)
async def admin_overview(
    current_user: AdminGuard,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AdminDashboardMetrics:
    return await AdminService(db).get_dashboard_metrics(viewer_role=current_user.role)


@router.get(
    "/users",
    response_model=PaginatedResponse[AdminStudentListItem],
    summary="Search and filter registered students for administrative review",
)
async def admin_list_students(
    _admin: AdminGuard,
    db: Annotated[AsyncSession, Depends(get_db)],
    q: str | None = Query(default=None, max_length=120),
    status_filter: str = Query(default="all", alias="status"),
    page: int = Query(default=1, ge=1, le=500),
    page_size: int = Query(default=20, ge=1, le=100),
) -> PaginatedResponse[AdminStudentListItem]:
    return await AdminService(db).list_students(
        q=q,
        status_filter=status_filter,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/users/{user_id}",
    response_model=AdminStudentDetail,
    summary="Inspect a student's profile, verification status, reports & session summary",
)
async def admin_get_student(
    user_id: uuid.UUID,
    _admin: AdminGuard,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AdminStudentDetail:
    return await AdminService(db).get_student_detail(user_id)


@router.post(
    "/users/{user_id}/suspend",
    response_model=AdminStudentDetail,
    summary="Suspend a student account with mandatory audit reason (Admin only)",
)
async def admin_suspend_student(
    user_id: uuid.UUID,
    payload: AdminAccountStatusAction,
    admin_user: StrictAdminGuard,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AdminStudentDetail:
    return await AdminService(db).suspend_account(admin_user, user_id, payload)


@router.post(
    "/users/{user_id}/restore",
    response_model=AdminStudentDetail,
    summary="Restore a suspended student account with audit note (Admin only)",
)
async def admin_restore_student(
    user_id: uuid.UUID,
    payload: AdminAccountStatusAction,
    admin_user: StrictAdminGuard,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AdminStudentDetail:
    return await AdminService(db).restore_account(admin_user, user_id, payload)


@router.get(
    "/reports",
    response_model=list[AdminReportPublic],
    summary="List content, user & message moderation reports",
)
async def admin_list_reports(
    _admin: AdminGuard,
    db: Annotated[AsyncSession, Depends(get_db)],
    status_filter: str = Query(default="open", alias="status"),
    target_type: str = Query(default="all"),
) -> list[AdminReportPublic]:
    return await AdminService(db).list_reports(
        status_filter=status_filter,
        target_type=target_type,
    )


@router.post(
    "/reports/{report_id}/resolve",
    response_model=AdminReportPublic,
    summary="Resolve or dismiss a moderation report with mandatory resolution note",
)
async def admin_resolve_report(
    report_id: uuid.UUID,
    payload: AdminReportResolve,
    admin_user: AdminGuard,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AdminReportPublic:
    if payload.suspend_target_user and admin_user.role != UserRole.ADMIN.value:
        raise ForbiddenError(
            "Only administrators may suspend accounts while resolving reports."
        )
    return await AdminService(db).resolve_report(admin_user, report_id, payload)


@router.get(
    "/moderation-history",
    response_model=list[ModerationHistoryEntry],
    summary="Read immutable moderation & administrative audit history",
)
async def admin_moderation_history(
    _admin: AdminGuard,
    db: Annotated[AsyncSession, Depends(get_db)],
    limit: int = Query(default=50, ge=1, le=200),
) -> list[ModerationHistoryEntry]:
    return await AdminService(db).list_moderation_history(limit=limit)


@router.get(
    "/colleges",
    response_model=list[CollegePublic],
    summary="List and search colleges for verification & deduplication management",
)
async def admin_list_colleges(
    _admin: AdminGuard,
    db: Annotated[AsyncSession, Depends(get_db)],
    q: str | None = Query(default=None, max_length=120),
) -> list[CollegePublic]:
    return await AdminService(db).list_colleges_admin(q=q)


@router.patch(
    "/colleges/{college_id}",
    response_model=CollegePublic,
    summary="Update college details or verification status (Admin only)",
)
async def admin_update_college(
    college_id: uuid.UUID,
    payload: AdminCollegeUpdate,
    admin_user: StrictAdminGuard,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CollegePublic:
    return await AdminService(db).update_college(admin_user, college_id, payload)


@router.post(
    "/colleges/merge",
    response_model=AdminCollegeMergeResult,
    summary="Merge a duplicate college into a verified canonical college (Admin only)",
)
async def admin_merge_colleges(
    payload: AdminCollegeMergeRequest,
    admin_user: StrictAdminGuard,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AdminCollegeMergeResult:
    return await AdminService(db).merge_colleges(admin_user, payload)


@router.get(
    "/skill-categories",
    response_model=list[SkillCategoryPublic],
    summary="List all skill categories (including inactive) for admin management",
)
async def admin_list_skill_categories(
    _admin: AdminGuard,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[SkillCategoryPublic]:
    return await SkillService(db).list_categories(include_inactive=True)


@router.post(
    "/skill-categories",
    response_model=SkillCategoryPublic,
    status_code=status.HTTP_201_CREATED,
    summary="Create a skill category",
)
async def admin_create_skill_category(
    payload: SkillCategoryCreate,
    _admin: AdminGuard,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> SkillCategoryPublic:
    return await SkillService(db).create_category(payload)


@router.patch(
    "/skill-categories/{category_id}",
    response_model=SkillCategoryPublic,
    summary="Update a skill category",
)
async def admin_update_skill_category(
    category_id: uuid.UUID,
    payload: SkillCategoryUpdate,
    _admin: AdminGuard,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> SkillCategoryPublic:
    return await SkillService(db).update_category(category_id, payload)


@router.get(
    "/skills",
    response_model=list[SkillPublic],
    summary="List all skills (including inactive) for admin management",
)
async def admin_list_skills(
    _admin: AdminGuard,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[SkillPublic]:
    return await SkillService(db).list_skills(include_inactive=True)


@router.post(
    "/skills",
    response_model=SkillPublic,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new skill in the catalog",
)
async def admin_create_skill(
    payload: SkillAdminCreate,
    _admin: AdminGuard,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> SkillPublic:
    return await SkillService(db).create_skill(payload)


@router.patch(
    "/skills/{skill_id}",
    response_model=SkillPublic,
    summary="Update or activate/deactivate a skill in the catalog",
)
async def admin_update_skill(
    skill_id: uuid.UUID,
    payload: SkillAdminUpdate,
    _admin: AdminGuard,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> SkillPublic:
    return await SkillService(db).update_skill(skill_id, payload)


@router.post(
    "/alerts",
    response_model=NotificationPublic,
    status_code=status.HTTP_201_CREATED,
    summary="Send a persistent administrative alert notification to a student",
)
async def admin_send_alert(
    payload: AdminAlertCreate,
    admin_user: AdminGuard,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> NotificationPublic:
    repo = RequestRepository(db)
    notif = await repo.add_notification(
        user_id=payload.target_user_id,
        event_type="admin_alert",
        title=payload.title.strip(),
        body=payload.body.strip(),
        entity_type="admin_alert",
    )
    await repo.add_audit(
        entity_type="admin_alert",
        entity_id=payload.target_user_id,
        actor_id=admin_user.id,
        action="sent",
        from_status=None,
        to_status="sent",
        metadata={"title": payload.title.strip()},
    )
    await db.commit()
    await db.refresh(notif)
    return NotificationPublic.model_validate(notif)


@router.get(
    "/policy",
    response_model=CreditPolicyPublic,
    summary="Read configurable skill credit policy",
)
async def admin_get_policy(
    _admin: AdminGuard,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CreditPolicyPublic:
    return await WalletService(db).get_policy_public()


@router.patch(
    "/policy",
    response_model=CreditPolicyPublic,
    summary="Update configurable skill credit values & session durations (Admin only)",
)
async def admin_update_policy(
    payload: CreditPolicyUpdate,
    admin_user: StrictAdminGuard,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CreditPolicyPublic:
    return await WalletService(db).update_policy(admin_user, payload)


@router.get(
    "/ledger",
    response_model=PaginatedResponse[CreditLedgerTransactionPublic],
    summary="Review platform-wide credit ledger records and flagged unusual activity",
)
async def admin_list_ledger(
    _admin: AdminGuard,
    db: Annotated[AsyncSession, Depends(get_db)],
    flagged_unusual: bool = Query(default=False),
    page: int = Query(default=1, ge=1, le=500),
    page_size: int = Query(default=30, ge=1, le=100),
) -> PaginatedResponse[CreditLedgerTransactionPublic]:
    return await WalletService(db).admin_list_ledger(
        page=page,
        page_size=page_size,
        flagged_unusual=flagged_unusual,
    )


@router.post(
    "/wallet/adjust",
    response_model=CreditLedgerTransactionPublic,
    status_code=status.HTTP_201_CREATED,
    summary="Perform an auditable administrative credit balance adjustment (Admin only)",
)
async def admin_adjust_wallet(
    payload: AdminWalletAdjustmentCreate,
    admin_user: StrictAdminGuard,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CreditLedgerTransactionPublic:
    return await WalletService(db).admin_adjust_wallet(admin_user, payload)


@router.get(
    "/disputes",
    response_model=list[SessionDisputePublic],
    summary="List open and historical session disputes for moderator review",
)
async def admin_list_disputes(
    _admin: AdminGuard,
    db: Annotated[AsyncSession, Depends(get_db)],
    status_filter: str = Query(default="all", alias="status"),
) -> list[SessionDisputePublic]:
    return await WalletService(db).list_disputes(status=status_filter)


@router.post(
    "/disputes/{dispute_id}/resolve",
    response_model=SessionDisputePublic,
    summary="Resolve a disputed session and execute wallet settlement/refund",
)
async def admin_resolve_dispute(
    dispute_id: uuid.UUID,
    payload: SessionDisputeResolve,
    admin_user: AdminGuard,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> SessionDisputePublic:
    return await WalletService(db).resolve_dispute(admin_user, dispute_id, payload)
