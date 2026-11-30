"""Database repository for Quick Help, Learning Requests, Audits, Notifications & Reports."""
import uuid
from datetime import UTC, datetime

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.profile import Profile
from app.models.requests import (
    ContentReport,
    LearningRequest,
    Notification,
    QuickHelpInterest,
    QuickHelpRequest,
    RequestAuditLog,
)
from app.models.safety import UserBlock
from app.models.user import User


def ensure_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


class RequestRepository:
    """Data-access layer for Phase 5 request workflows, audits, reports & notifications."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_blocked_ids(self, viewer_id: uuid.UUID) -> set[uuid.UUID]:
        stmt = select(UserBlock.blocker_id, UserBlock.blocked_id).where(
            or_(UserBlock.blocker_id == viewer_id, UserBlock.blocked_id == viewer_id)
        )
        rows = (await self.session.execute(stmt)).all()
        blocked: set[uuid.UUID] = set()
        for blocker_id, blocked_id in rows:
            blocked.add(blocked_id if blocker_id == viewer_id else blocker_id)
        return blocked

    async def are_blocked(self, user_a: uuid.UUID, user_b: uuid.UUID) -> bool:
        stmt = select(UserBlock).where(
            or_(
                (UserBlock.blocker_id == user_a) & (UserBlock.blocked_id == user_b),
                (UserBlock.blocker_id == user_b) & (UserBlock.blocked_id == user_a),
            )
        )
        return (await self.session.execute(stmt)).scalar_one_or_none() is not None

    async def get_peers_map(
        self,
        model_cls: type[Profile] | type[User],
        user_ids: list[uuid.UUID],
    ) -> dict[uuid.UUID, Profile | User]:
        if not user_ids:
            return {}
        rows = (
            await self.session.execute(select(model_cls).where(model_cls.id.in_(set(user_ids))))
        ).scalars().all()
        return {row.id: row for row in rows}

    async def add_audit(
        self,
        *,
        entity_type: str,
        entity_id: uuid.UUID,
        actor_id: uuid.UUID | None,
        action: str,
        from_status: str | None,
        to_status: str | None,
        metadata: dict | None = None,
    ) -> RequestAuditLog:
        entry = RequestAuditLog(
            entity_type=entity_type,
            entity_id=entity_id,
            actor_id=actor_id,
            action=action,
            from_status=from_status,
            to_status=to_status,
            extra_metadata=metadata or {},
        )
        self.session.add(entry)
        return entry

    async def list_audits(
        self, entity_type: str, entity_id: uuid.UUID
    ) -> list[RequestAuditLog]:
        stmt = (
            select(RequestAuditLog)
            .where(
                RequestAuditLog.entity_type == entity_type,
                RequestAuditLog.entity_id == entity_id,
            )
            .order_by(RequestAuditLog.created_at.asc())
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def add_notification(
        self,
        *,
        user_id: uuid.UUID,
        event_type: str,
        title: str,
        body: str,
        entity_type: str | None = None,
        entity_id: uuid.UUID | None = None,
    ) -> Notification:
        from app.models.challenges import NotificationPreference

        pref = await self.session.get(NotificationPreference, user_id)
        pref_map = {
            "new_message": "in_app_messages",
            "session_request": "in_app_sessions",
            "session_updated": "in_app_sessions",
            "learning_request": "in_app_requests",
            "quick_help": "in_app_requests",
            "challenge_result": "in_app_challenges",
            "challenge_published": "in_app_challenges",
            "credit_transaction": "in_app_credits",
            "review_received": "in_app_sessions",
            "badge_earned": "in_app_challenges",
        }
        pref_attr = pref_map.get(event_type)
        if pref is not None and pref_attr is not None and not getattr(pref, pref_attr, True):
            return Notification(
                user_id=user_id,
                event_type=event_type,
                title=title,
                body=body,
                entity_type=entity_type,
                entity_id=entity_id,
            )

        notif = Notification(
            user_id=user_id,
            event_type=event_type,
            title=title,
            body=body,
            entity_type=entity_type,
            entity_id=entity_id,
        )
        self.session.add(notif)
        return notif

    async def list_notifications(
        self,
        *,
        user_id: uuid.UUID,
        unread_only: bool = False,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Notification], int, int]:
        base = select(Notification).where(Notification.user_id == user_id)
        if unread_only:
            base = base.where(Notification.is_read.is_(False))

        total = int(
            (await self.session.execute(select(func.count()).select_from(base.subquery())))
            .scalar_one()
        )
        unread_count = int(
            (
                await self.session.execute(
                    select(func.count(Notification.id)).where(
                        Notification.user_id == user_id,
                        Notification.is_read.is_(False),
                    )
                )
            ).scalar_one()
        )
        items = list(
            (
                await self.session.execute(
                    base.order_by(Notification.created_at.desc())
                    .offset((page - 1) * page_size)
                    .limit(page_size)
                )
            )
            .scalars()
            .all()
        )
        return items, unread_count, total

    async def mark_notification_read(
        self, *, user_id: uuid.UUID, notification_id: uuid.UUID
    ) -> Notification | None:
        notif = (
            await self.session.execute(
                select(Notification).where(
                    Notification.id == notification_id,
                    Notification.user_id == user_id,
                )
            )
        ).scalar_one_or_none()
        if notif is None:
            return None
        if not notif.is_read:
            notif.is_read = True
            notif.read_at = datetime.now(UTC)
        return notif

    async def mark_all_notifications_read(self, *, user_id: uuid.UUID) -> int:
        now = datetime.now(UTC)
        res = await self.session.execute(
            update(Notification)
            .where(Notification.user_id == user_id, Notification.is_read.is_(False))
            .values(is_read=True, read_at=now)
        )
        return int(res.rowcount or 0)

    # --- Quick Help ---

    async def expire_stale_quick_help(self) -> None:
        now = datetime.now(UTC)
        stale = (
            await self.session.execute(
                select(QuickHelpRequest).where(
                    QuickHelpRequest.status == "open",
                    QuickHelpRequest.expires_at < now,
                )
            )
        ).scalars().all()
        for req in stale:
            req.status = "expired"
            await self.add_audit(
                entity_type="quick_help",
                entity_id=req.id,
                actor_id=None,
                action="expired",
                from_status="open",
                to_status="expired",
                metadata={"reason": "expiry_timestamp_passed"},
            )

    async def get_quick_help(self, request_id: uuid.UUID) -> QuickHelpRequest | None:
        return (
            await self.session.execute(
                select(QuickHelpRequest).where(QuickHelpRequest.id == request_id)
            )
        ).scalar_one_or_none()

    async def find_duplicate_active_quick_help(
        self, *, requester_id: uuid.UUID, skill_id: uuid.UUID, title: str
    ) -> QuickHelpRequest | None:
        norm = " ".join(title.split()).lower()
        rows = (
            await self.session.execute(
                select(QuickHelpRequest).where(
                    QuickHelpRequest.requester_id == requester_id,
                    QuickHelpRequest.skill_id == skill_id,
                    QuickHelpRequest.status.in_(("open", "in_progress")),
                )
            )
        ).scalars().all()
        for row in rows:
            if " ".join(row.title.split()).lower() == norm:
                return row
        return None

    async def list_quick_help(
        self,
        *,
        model_cls: type[Profile] | type[User],
        viewer_id: uuid.UUID | None,
        scope: str = "all",
        status: str | None = "open",
        skill_id: uuid.UUID | None = None,
        difficulty_level: str | None = None,
        preferred_format: str | None = None,
        q: str | None = None,
        page: int = 1,
        page_size: int = 12,
    ) -> tuple[list[QuickHelpRequest], int]:
        await self.expire_stale_quick_help()

        stmt = select(QuickHelpRequest).join(
            model_cls, model_cls.id == QuickHelpRequest.requester_id
        )
        stmt = stmt.where(model_cls.is_active.is_(True), model_cls.is_suspended.is_(False))

        if viewer_id is not None:
            blocked_ids = await self.get_blocked_ids(viewer_id)
            if blocked_ids:
                stmt = stmt.where(QuickHelpRequest.requester_id.notin_(blocked_ids))
            if scope == "mine":
                stmt = stmt.where(QuickHelpRequest.requester_id == viewer_id)
            elif scope == "others":
                stmt = stmt.where(QuickHelpRequest.requester_id != viewer_id)

        if status and scope != "mine" or status and scope == "mine" and status != "all":
            stmt = stmt.where(QuickHelpRequest.status == status)

        if skill_id is not None:
            stmt = stmt.where(QuickHelpRequest.skill_id == skill_id)
        if difficulty_level:
            stmt = stmt.where(QuickHelpRequest.difficulty_level == difficulty_level)
        if preferred_format:
            stmt = stmt.where(QuickHelpRequest.preferred_format == preferred_format)
        if q and q.strip():
            term = f"%{q.strip()}%"
            stmt = stmt.where(
                or_(
                    QuickHelpRequest.title.ilike(term),
                    QuickHelpRequest.description.ilike(term),
                )
            )

        total = int(
            (await self.session.execute(select(func.count()).select_from(stmt.subquery())))
            .scalar_one()
        )
        items = list(
            (
                await self.session.execute(
                    stmt.order_by(QuickHelpRequest.created_at.desc())
                    .offset((page - 1) * page_size)
                    .limit(page_size)
                )
            )
            .scalars()
            .all()
        )
        return items, total

    async def list_quick_help_interests(
        self, request_ids: list[uuid.UUID]
    ) -> dict[uuid.UUID, list[QuickHelpInterest]]:
        if not request_ids:
            return {}
        rows = (
            await self.session.execute(
                select(QuickHelpInterest)
                .where(QuickHelpInterest.request_id.in_(set(request_ids)))
                .order_by(QuickHelpInterest.created_at.asc())
            )
        ).scalars().all()
        grouped: dict[uuid.UUID, list[QuickHelpInterest]] = {}
        for row in rows:
            grouped.setdefault(row.request_id, []).append(row)
        return grouped

    async def get_interest(self, interest_id: uuid.UUID) -> QuickHelpInterest | None:
        return (
            await self.session.execute(
                select(QuickHelpInterest).where(QuickHelpInterest.id == interest_id)
            )
        ).scalar_one_or_none()

    async def get_interest_by_pair(
        self, *, request_id: uuid.UUID, helper_id: uuid.UUID
    ) -> QuickHelpInterest | None:
        return (
            await self.session.execute(
                select(QuickHelpInterest).where(
                    QuickHelpInterest.request_id == request_id,
                    QuickHelpInterest.helper_id == helper_id,
                )
            )
        ).scalar_one_or_none()

    # --- Learning Requests ---

    async def expire_stale_learning_requests(self) -> None:
        now = datetime.now(UTC)
        stale = (
            await self.session.execute(
                select(LearningRequest).where(
                    LearningRequest.status == "pending",
                    LearningRequest.expires_at < now,
                )
            )
        ).scalars().all()
        for req in stale:
            req.status = "expired"
            await self.add_audit(
                entity_type="learning_request",
                entity_id=req.id,
                actor_id=None,
                action="expired",
                from_status="pending",
                to_status="expired",
                metadata={"reason": "expiry_timestamp_passed"},
            )

    async def get_learning_request(self, request_id: uuid.UUID) -> LearningRequest | None:
        return (
            await self.session.execute(
                select(LearningRequest).where(LearningRequest.id == request_id)
            )
        ).scalar_one_or_none()

    async def find_duplicate_active_learning_request(
        self, *, requester_id: uuid.UUID, mentor_id: uuid.UUID, skill_id: uuid.UUID
    ) -> LearningRequest | None:
        return (
            await self.session.execute(
                select(LearningRequest).where(
                    LearningRequest.requester_id == requester_id,
                    LearningRequest.mentor_id == mentor_id,
                    LearningRequest.skill_id == skill_id,
                    LearningRequest.status.in_(("pending", "accepted", "scheduled")),
                )
            )
        ).scalar_one_or_none()

    async def list_learning_requests(
        self,
        *,
        user_id: uuid.UUID,
        box: str = "all",
        status: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[LearningRequest], int]:
        await self.expire_stale_learning_requests()

        stmt = select(LearningRequest)
        if box == "incoming":
            stmt = stmt.where(LearningRequest.mentor_id == user_id)
        elif box == "outgoing":
            stmt = stmt.where(LearningRequest.requester_id == user_id)
        else:
            stmt = stmt.where(
                or_(
                    LearningRequest.requester_id == user_id,
                    LearningRequest.mentor_id == user_id,
                )
            )

        if status and status != "all":
            stmt = stmt.where(LearningRequest.status == status)

        total = int(
            (await self.session.execute(select(func.count()).select_from(stmt.subquery())))
            .scalar_one()
        )
        items = list(
            (
                await self.session.execute(
                    stmt.order_by(LearningRequest.created_at.desc())
                    .offset((page - 1) * page_size)
                    .limit(page_size)
                )
            )
            .scalars()
            .all()
        )
        return items, total

    async def create_report(
        self,
        *,
        reporter_id: uuid.UUID,
        target_type: str,
        target_id: uuid.UUID,
        reason: str,
        details: str | None,
    ) -> ContentReport:
        existing = (
            await self.session.execute(
                select(ContentReport).where(
                    ContentReport.reporter_id == reporter_id,
                    ContentReport.target_type == target_type,
                    ContentReport.target_id == target_id,
                    ContentReport.status == "open",
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            return existing
        report = ContentReport(
            reporter_id=reporter_id,
            target_type=target_type,
            target_id=target_id,
            reason=reason.strip(),
            details=details.strip() if details else None,
        )
        self.session.add(report)
        await self.session.flush()
        return report
