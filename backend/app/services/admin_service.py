"""Phase 9 Administration, User Governance, Moderation, Audit & College Merge Service."""
import uuid
from datetime import UTC, datetime

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.models.college import College, CollegeRequest
from app.models.messaging import Message
from app.models.profile import Profile
from app.models.requests import (
    ContentReport,
    LearningRequest,
    QuickHelpRequest,
    RequestAuditLog,
)
from app.models.safety import SkillSession
from app.models.user import User, UserRole
from app.models.wallet import CreditLedgerTransaction, SessionDispute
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
from app.schemas.requests import PeerSummary
from app.utils.pagination import compute_total_pages


def _to_peer(account: Profile | User | None) -> PeerSummary | None:
    if account is None:
        return None
    return PeerSummary(
        id=account.id,
        username=account.username,
        full_name=account.full_name,
        avatar_url=account.avatar_url,
        college_name=account.college_name,
        college_verified=account.college_verified,
    )


class AdminService:
    """Backend service backing the Growvia administration & moderation console."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = RequestRepository(session)

    def _model_cls(self) -> type[Profile] | type[User]:
        return Profile if get_settings().SUPABASE_URL else User

    async def get_dashboard_metrics(self, viewer_role: str) -> AdminDashboardMetrics:
        """Compute genuine database-derived metrics across students, sessions, reports & credits."""
        model = self._model_cls()

        total_users = int(
            (await self.session.execute(select(func.count(model.id)))).scalar_one()
        )
        email_verified_users = int(
            (
                await self.session.execute(
                    select(func.count(model.id)).where(model.email_verified.is_(True))
                )
            ).scalar_one()
        )
        college_verified_users = int(
            (
                await self.session.execute(
                    select(func.count(model.id)).where(model.college_verified.is_(True))
                )
            ).scalar_one()
        )
        active_users = int(
            (
                await self.session.execute(
                    select(func.count(model.id)).where(
                        model.is_active.is_(True),
                        model.is_suspended.is_(False),
                    )
                )
            ).scalar_one()
        )
        suspended_users = int(
            (
                await self.session.execute(
                    select(func.count(model.id)).where(model.is_suspended.is_(True))
                )
            ).scalar_one()
        )
        completed_sessions_count = int(
            (
                await self.session.execute(
                    select(func.count(SkillSession.id)).where(
                        SkillSession.status == "completed"
                    )
                )
            ).scalar_one()
        )
        pending_qh = int(
            (
                await self.session.execute(
                    select(func.count(QuickHelpRequest.id)).where(
                        QuickHelpRequest.status == "open"
                    )
                )
            ).scalar_one()
        )
        pending_lr = int(
            (
                await self.session.execute(
                    select(func.count(LearningRequest.id)).where(
                        LearningRequest.status == "pending"
                    )
                )
            ).scalar_one()
        )
        open_disputes_count = int(
            (
                await self.session.execute(
                    select(func.count(SessionDispute.id)).where(
                        SessionDispute.status == "open"
                    )
                )
            ).scalar_one()
        )
        open_reports_count = int(
            (
                await self.session.execute(
                    select(func.count(ContentReport.id)).where(
                        ContentReport.status == "open"
                    )
                )
            ).scalar_one()
        )
        tx_stats = (
            await self.session.execute(
                select(
                    func.count(CreditLedgerTransaction.id),
                    func.coalesce(func.sum(CreditLedgerTransaction.amount), 0),
                )
            )
        ).one()
        pending_college_requests_count = int(
            (
                await self.session.execute(
                    select(func.count(CollegeRequest.id)).where(
                        CollegeRequest.status == "pending"
                    )
                )
            ).scalar_one()
        )

        return AdminDashboardMetrics(
            total_users=total_users,
            email_verified_users=email_verified_users,
            college_verified_users=college_verified_users,
            active_users=active_users,
            suspended_users=suspended_users,
            completed_sessions_count=completed_sessions_count,
            pending_requests_count=pending_qh + pending_lr,
            open_disputes_count=open_disputes_count,
            open_reports_count=open_reports_count,
            total_credit_transactions=int(tx_stats[0] or 0),
            total_credits_circulated=int(tx_stats[1] or 0),
            pending_college_requests_count=pending_college_requests_count,
            viewer_role=viewer_role,
        )

    async def list_students(
        self,
        *,
        q: str | None = None,
        status_filter: str = "all",
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedResponse[AdminStudentListItem]:
        model = self._model_cls()
        stmt = select(model)
        if q and q.strip():
            term = f"%{q.strip()}%"
            stmt = stmt.where(
                or_(
                    model.full_name.ilike(term),
                    model.username.ilike(term),
                    model.email.ilike(term),
                    model.college_name.ilike(term),
                )
            )
        if status_filter == "active":
            stmt = stmt.where(model.is_active.is_(True), model.is_suspended.is_(False))
        elif status_filter == "suspended":
            stmt = stmt.where(model.is_suspended.is_(True))
        elif status_filter == "verified":
            stmt = stmt.where(model.email_verified.is_(True))

        total = int(
            (await self.session.execute(select(func.count()).select_from(stmt.subquery())))
            .scalar_one()
        )
        rows = list(
            (
                await self.session.execute(
                    stmt.order_by(model.created_at.desc())
                    .offset((page - 1) * page_size)
                    .limit(page_size)
                )
            )
            .scalars()
            .all()
        )

        user_ids = [r.id for r in rows]
        report_counts: dict[uuid.UUID, int] = {}
        if user_ids:
            rep_rows = (
                await self.session.execute(
                    select(ContentReport.target_id, func.count(ContentReport.id))
                    .where(
                        ContentReport.target_type == "user",
                        ContentReport.target_id.in_(user_ids),
                    )
                    .group_by(ContentReport.target_id)
                )
            ).all()
            report_counts = {uid: int(cnt) for uid, cnt in rep_rows}

        items = [
            AdminStudentListItem(
                id=r.id,
                username=r.username,
                full_name=r.full_name,
                email=r.email,
                role=r.role,
                college_id=r.college_id,
                college_name=r.college_name,
                city=r.city,
                state=r.state,
                is_active=r.is_active,
                is_suspended=r.is_suspended,
                email_verified=r.email_verified,
                college_verified=r.college_verified,
                onboarding_completed=r.onboarding_completed,
                credit_balance=r.credit_balance,
                reports_against_count=report_counts.get(r.id, 0),
                created_at=r.created_at,
            )
            for r in rows
        ]
        return PaginatedResponse[AdminStudentListItem](
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=compute_total_pages(total, page_size),
        )

    async def get_student_detail(self, user_id: uuid.UUID) -> AdminStudentDetail:
        model = self._model_cls()
        target = await self.session.get(model, user_id)
        if target is None:
            raise NotFoundError("Student account not found.")

        reports_count = int(
            (
                await self.session.execute(
                    select(func.count(ContentReport.id)).where(
                        ContentReport.target_type == "user",
                        ContentReport.target_id == user_id,
                    )
                )
            ).scalar_one()
        )
        completed_sessions = int(
            (
                await self.session.execute(
                    select(func.count(SkillSession.id)).where(
                        SkillSession.status == "completed",
                        or_(
                            SkillSession.mentor_id == user_id,
                            SkillSession.learner_id == user_id,
                        ),
                    )
                )
            ).scalar_one()
        )
        open_disputes = int(
            (
                await self.session.execute(
                    select(func.count(SessionDispute.id)).where(
                        SessionDispute.status == "open",
                        or_(
                            SessionDispute.opened_by == user_id,
                            SessionDispute.against_user_id == user_id,
                        ),
                    )
                )
            ).scalar_one()
        )

        return AdminStudentDetail(
            id=target.id,
            username=target.username,
            full_name=target.full_name,
            email=target.email,
            role=target.role,
            college_id=target.college_id,
            college_name=target.college_name,
            city=target.city,
            state=target.state,
            is_active=target.is_active,
            is_suspended=target.is_suspended,
            email_verified=target.email_verified,
            college_verified=target.college_verified,
            onboarding_completed=target.onboarding_completed,
            credit_balance=target.credit_balance,
            reports_against_count=reports_count,
            created_at=target.created_at,
            degree=target.degree,
            branch=target.branch,
            graduation_year=target.graduation_year,
            bio=target.bio,
            profile_visibility=target.profile_visibility,
            completed_sessions_count=completed_sessions,
            open_disputes_count=open_disputes,
            last_active_at=target.last_active_at,
        )

    async def suspend_account(
        self,
        admin_user: Profile | User,
        target_user_id: uuid.UUID,
        payload: AdminAccountStatusAction,
    ) -> AdminStudentDetail:
        model = self._model_cls()
        target = await self.session.get(model, target_user_id)
        if target is None:
            raise NotFoundError("Target student account not found.")
        if target.id == admin_user.id:
            raise BadRequestError("Administrators cannot suspend their own account.")
        if target.role == UserRole.ADMIN.value:
            raise ForbiddenError("Administrator accounts cannot be suspended via moderation.")
        if target.is_suspended:
            raise ConflictError("Account is already suspended.")

        target.is_suspended = True
        reason = payload.reason.strip()
        await self.repo.add_audit(
            entity_type="user",
            entity_id=target.id,
            actor_id=admin_user.id,
            action="suspended",
            from_status="active",
            to_status="suspended",
            metadata={"reason": reason, "username": target.username},
        )
        await self.repo.add_notification(
            user_id=target.id,
            event_type="admin_alert",
            title="Account suspended by moderation",
            body=f"Your account has been suspended. Reason: {reason}",
            entity_type="user",
            entity_id=target.id,
        )
        await self.session.commit()
        return await self.get_student_detail(target.id)

    async def restore_account(
        self,
        admin_user: Profile | User,
        target_user_id: uuid.UUID,
        payload: AdminAccountStatusAction,
    ) -> AdminStudentDetail:
        model = self._model_cls()
        target = await self.session.get(model, target_user_id)
        if target is None:
            raise NotFoundError("Target student account not found.")
        if not target.is_suspended:
            raise ConflictError("Account is not suspended.")

        target.is_suspended = False
        reason = payload.reason.strip()
        await self.repo.add_audit(
            entity_type="user",
            entity_id=target.id,
            actor_id=admin_user.id,
            action="restored",
            from_status="suspended",
            to_status="active",
            metadata={"reason": reason, "username": target.username},
        )
        await self.repo.add_notification(
            user_id=target.id,
            event_type="admin_alert",
            title="Account restored",
            body=f"Your Growvia account access was restored. Note: {reason}",
            entity_type="user",
            entity_id=target.id,
        )
        await self.session.commit()
        return await self.get_student_detail(target.id)

    async def list_reports(
        self,
        *,
        status_filter: str = "open",
        target_type: str = "all",
    ) -> list[AdminReportPublic]:
        stmt = select(ContentReport)
        if status_filter and status_filter != "all":
            stmt = stmt.where(ContentReport.status == status_filter)
        if target_type and target_type != "all":
            if target_type == "content":
                stmt = stmt.where(
                    ContentReport.target_type.in_(("quick_help", "learning_request"))
                )
            else:
                stmt = stmt.where(ContentReport.target_type == target_type)

        rows = list(
            (await self.session.execute(stmt.order_by(ContentReport.created_at.desc())))
            .scalars()
            .all()
        )
        if not rows:
            return []

        user_ids: list[uuid.UUID] = []
        qh_ids: list[uuid.UUID] = []
        lr_ids: list[uuid.UUID] = []
        msg_ids: list[uuid.UUID] = []
        for r in rows:
            user_ids.append(r.reporter_id)
            if r.reviewed_by:
                user_ids.append(r.reviewed_by)
            if r.target_type == "user":
                user_ids.append(r.target_id)
            elif r.target_type == "quick_help":
                qh_ids.append(r.target_id)
            elif r.target_type == "learning_request":
                lr_ids.append(r.target_id)
            elif r.target_type == "message":
                msg_ids.append(r.target_id)

        qh_map: dict[uuid.UUID, QuickHelpRequest] = {}
        if qh_ids:
            qh_rows = (
                await self.session.execute(
                    select(QuickHelpRequest).where(QuickHelpRequest.id.in_(set(qh_ids)))
                )
            ).scalars().all()
            qh_map = {q.id: q for q in qh_rows}
            user_ids.extend(q.requester_id for q in qh_rows)

        lr_map: dict[uuid.UUID, LearningRequest] = {}
        if lr_ids:
            lr_rows = (
                await self.session.execute(
                    select(LearningRequest).where(LearningRequest.id.in_(set(lr_ids)))
                )
            ).scalars().all()
            lr_map = {lr.id: lr for lr in lr_rows}
            user_ids.extend(lr.requester_id for lr in lr_rows)

        msg_map: dict[uuid.UUID, Message] = {}
        if msg_ids:
            msg_rows = (
                await self.session.execute(
                    select(Message).where(Message.id.in_(set(msg_ids)))
                )
            ).scalars().all()
            msg_map = {m.id: m for m in msg_rows}
            user_ids.extend(m.sender_id for m in msg_rows)

        peers = await self.repo.get_peers_map(self._model_cls(), user_ids)

        results: list[AdminReportPublic] = []
        for r in rows:
            summary: str | None = None
            owner: PeerSummary | None = None
            if r.target_type == "user":
                target_u = peers.get(r.target_id)
                owner = _to_peer(target_u)
                summary = (
                    f"Account @{target_u.username} ({target_u.full_name})"
                    if target_u
                    else "Student account"
                )
            elif r.target_type == "quick_help":
                qh = qh_map.get(r.target_id)
                if qh is not None:
                    summary = f"Quick Help: {qh.title}"
                    owner = _to_peer(peers.get(qh.requester_id))
            elif r.target_type == "learning_request":
                lr = lr_map.get(r.target_id)
                if lr is not None:
                    summary = f"Learning Request: {lr.title}"
                    owner = _to_peer(peers.get(lr.requester_id))
            elif r.target_type == "message":
                msg = msg_map.get(r.target_id)
                if msg is not None:
                    excerpt = msg.body[:120] if msg.body else "[Attachment message]"
                    summary = f"Message: \"{excerpt}\""
                    owner = _to_peer(peers.get(msg.sender_id))

            results.append(
                AdminReportPublic(
                    id=r.id,
                    reporter_id=r.reporter_id,
                    reporter=_to_peer(peers.get(r.reporter_id)),
                    target_type=r.target_type,
                    target_id=r.target_id,
                    target_summary=summary,
                    target_owner=owner,
                    reason=r.reason,
                    details=r.details,
                    status=r.status,
                    resolution_note=r.resolution_note,
                    reviewed_by=r.reviewed_by,
                    reviewer=_to_peer(peers.get(r.reviewed_by)) if r.reviewed_by else None,
                    reviewed_at=r.reviewed_at,
                    created_at=r.created_at,
                )
            )
        return results

    async def resolve_report(
        self,
        admin_user: Profile | User,
        report_id: uuid.UUID,
        payload: AdminReportResolve,
    ) -> AdminReportPublic:
        report = await self.session.get(ContentReport, report_id)
        if report is None:
            raise NotFoundError("Report record not found.")
        if report.status != "open":
            raise ConflictError(f"Report is already closed ({report.status}).")

        prev_status = report.status
        report.status = payload.status
        report.resolution_note = payload.resolution_note.strip()
        report.reviewed_by = admin_user.id
        report.reviewed_at = datetime.now(UTC)

        target_user_id: uuid.UUID | None = None
        if report.target_type == "user":
            target_user_id = report.target_id
        elif report.target_type == "message":
            msg = await self.session.get(Message, report.target_id)
            target_user_id = msg.sender_id if msg else None
        elif report.target_type == "quick_help":
            qh = await self.session.get(QuickHelpRequest, report.target_id)
            target_user_id = qh.requester_id if qh else None
        elif report.target_type == "learning_request":
            lr = await self.session.get(LearningRequest, report.target_id)
            target_user_id = lr.requester_id if lr else None

        suspended_user = False
        if payload.suspend_target_user and target_user_id is not None:
            target_acc = await self.session.get(self._model_cls(), target_user_id)
            if (
                target_acc is not None
                and target_acc.id != admin_user.id
                and target_acc.role != UserRole.ADMIN.value
                and not target_acc.is_suspended
            ):
                target_acc.is_suspended = True
                suspended_user = True
                await self.repo.add_audit(
                    entity_type="user",
                    entity_id=target_acc.id,
                    actor_id=admin_user.id,
                    action="suspended",
                    from_status="active",
                    to_status="suspended",
                    metadata={
                        "reason": report.resolution_note,
                        "report_id": str(report.id),
                    },
                )

        await self.repo.add_audit(
            entity_type="content_report",
            entity_id=report.id,
            actor_id=admin_user.id,
            action=payload.status,
            from_status=prev_status,
            to_status=payload.status,
            metadata={
                "target_type": report.target_type,
                "resolution_note": report.resolution_note,
                "suspended_target_user": suspended_user,
            },
        )
        await self.repo.add_notification(
            user_id=report.reporter_id,
            event_type="admin_alert",
            title="Safety report reviewed",
            body=f"Your {report.target_type.replace('_', ' ')} report was marked {payload.status}.",
            entity_type="content_report",
            entity_id=report.id,
        )
        await self.session.commit()

        all_reports = await self.list_reports(status_filter="all")
        matched = next((item for item in all_reports if item.id == report.id), None)
        assert matched is not None
        return matched

    async def list_moderation_history(
        self, *, limit: int = 50
    ) -> list[ModerationHistoryEntry]:
        admin_entities = (
            "user",
            "content_report",
            "session_dispute",
            "credit_wallet",
            "credit_policy",
            "college",
            "college_request",
            "skill",
            "skill_category",
            "admin_alert",
        )
        stmt = (
            select(RequestAuditLog)
            .where(RequestAuditLog.entity_type.in_(admin_entities))
            .order_by(RequestAuditLog.created_at.desc())
            .limit(limit)
        )
        rows = list((await self.session.execute(stmt)).scalars().all())
        actor_ids = [r.actor_id for r in rows if r.actor_id is not None]
        actors = await self.repo.get_peers_map(self._model_cls(), actor_ids)
        return [
            ModerationHistoryEntry(
                id=r.id,
                entity_type=r.entity_type,
                entity_id=r.entity_id,
                actor_id=r.actor_id,
                actor=_to_peer(actors.get(r.actor_id)) if r.actor_id else None,
                action=r.action,
                from_status=r.from_status,
                to_status=r.to_status,
                metadata=r.extra_metadata or {},
                created_at=r.created_at,
            )
            for r in rows
        ]

    async def list_colleges_admin(
        self, *, q: str | None = None
    ) -> list[CollegePublic]:
        stmt = select(College)
        if q and q.strip():
            term = f"%{q.strip()}%"
            stmt = stmt.where(
                or_(
                    College.name.ilike(term),
                    College.city.ilike(term),
                    College.state.ilike(term),
                )
            )
        rows = list(
            (await self.session.execute(stmt.order_by(College.name.asc()).limit(100)))
            .scalars()
            .all()
        )
        return [CollegePublic.model_validate(c) for c in rows]

    async def update_college(
        self,
        admin_user: Profile | User,
        college_id: uuid.UUID,
        payload: AdminCollegeUpdate,
    ) -> CollegePublic:
        college = await self.session.get(College, college_id)
        if college is None:
            raise NotFoundError("College record not found.")

        prev_status = college.verification_status
        if payload.name is not None:
            college.name = " ".join(payload.name.split())
        if "short_name" in payload.model_fields_set:
            college.short_name = (
                payload.short_name.strip()
                if payload.short_name and payload.short_name.strip()
                else None
            )
        if payload.city is not None:
            college.city = " ".join(payload.city.split())
        if payload.state is not None:
            college.state = " ".join(payload.state.split())
        if payload.institution_type is not None:
            college.institution_type = payload.institution_type
        if payload.verification_status is not None:
            college.verification_status = payload.verification_status

        await self.repo.add_audit(
            entity_type="college",
            entity_id=college.id,
            actor_id=admin_user.id,
            action="updated",
            from_status=prev_status,
            to_status=college.verification_status,
            metadata={"college_name": college.name},
        )
        await self.session.commit()
        await self.session.refresh(college)
        return CollegePublic.model_validate(college)

    async def merge_colleges(
        self,
        admin_user: Profile | User,
        payload: AdminCollegeMergeRequest,
    ) -> AdminCollegeMergeResult:
        if payload.source_college_id == payload.target_college_id:
            raise BadRequestError("Source and target colleges must be different.")

        source = await self.session.get(College, payload.source_college_id)
        target = await self.session.get(College, payload.target_college_id)
        if source is None or target is None:
            raise NotFoundError("One or both college records were not found.")

        model = self._model_cls()
        reassigned = int(
            (
                await self.session.execute(
                    select(func.count(model.id)).where(model.college_id == source.id)
                )
            ).scalar_one()
        )

        # Re-point accounts on active table and also keep secondary table synchronized if needed.
        await self.session.execute(
            update(model)
            .where(model.college_id == source.id)
            .values(college_id=target.id, college_name=target.name)
        )
        secondary = User if model is Profile else Profile
        if secondary is Profile and get_settings().SUPABASE_URL or secondary is User:
            await self.session.execute(
                update(secondary)
                .where(secondary.college_id == source.id)
                .values(college_id=target.id, college_name=target.name)
            )

        merged_domains = sorted(
            {*(target.verified_domains or []), *(source.verified_domains or [])}
        )
        target.verified_domains = merged_domains
        if target.verification_status != "verified" and source.verification_status == "verified":
            target.verification_status = "verified"

        await self.repo.add_audit(
            entity_type="college",
            entity_id=target.id,
            actor_id=admin_user.id,
            action="merged",
            from_status=source.verification_status,
            to_status=target.verification_status,
            metadata={
                "removed_college_id": str(source.id),
                "removed_college_name": source.name,
                "target_college_name": target.name,
                "reassigned_accounts": reassigned,
                "reason": payload.reason.strip(),
            },
        )
        await self.session.execute(delete(College).where(College.id == source.id))
        await self.session.commit()

        return AdminCollegeMergeResult(
            target_college_id=target.id,
            removed_college_id=source.id,
            reassigned_accounts=reassigned,
            message=(
                f"Merged '{source.name}' into '{target.name}' "
                f"({reassigned} student account(s) reassigned)."
            ),
        )
