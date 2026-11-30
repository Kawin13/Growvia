"""Business rules, state-machine enforcement, credit checks, audits & notifications."""
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.models.profile import Profile
from app.models.requests import (
    LearningRequest,
    QuickHelpInterest,
    QuickHelpRequest,
)
from app.models.safety import SkillSession
from app.models.user import User, UserRole
from app.repositories.request_repository import RequestRepository, ensure_utc
from app.repositories.skill_repository import SkillRepository
from app.schemas.common import PaginatedResponse
from app.schemas.requests import (
    AuditLogPublic,
    ContentReportCreate,
    ContentReportPublic,
    LearningRequestCancel,
    LearningRequestCreate,
    LearningRequestDispute,
    LearningRequestPublic,
    LearningRequestReject,
    LearningRequestSchedule,
    NotificationListResponse,
    NotificationPublic,
    PeerSummary,
    QuickHelpCreate,
    QuickHelpInterestCreate,
    QuickHelpInterestPublic,
    QuickHelpInterestRespond,
    QuickHelpPublic,
    QuickHelpUpdate,
)
from app.schemas.skill import SkillPublic
from app.utils.pagination import compute_total_pages


def _require_active_account(account: Profile | User, label: str = "Account") -> None:
    if not account.is_active or account.is_suspended:
        raise ForbiddenError(f"{label} is inactive or suspended.")


def _to_peer_summary(account: Profile | User | None) -> PeerSummary | None:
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


class RequestService:
    """Enforces Quick Help, Learning Request, Credit, Audit & Notification rules."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = RequestRepository(session)
        self.skills_repo = SkillRepository(session)

    def _model_cls(self) -> type[Profile] | type[User]:
        return Profile if get_settings().SUPABASE_URL else User

    async def _get_account(self, user_id: uuid.UUID) -> Profile | User | None:
        model_cls = self._model_cls()
        peers = await self.repo.get_peers_map(model_cls, [user_id])
        return peers.get(user_id)

    async def _build_quick_help_public(
        self,
        items: list[QuickHelpRequest],
        viewer_id: uuid.UUID | None,
    ) -> list[QuickHelpPublic]:
        if not items:
            return []
        req_ids = [i.id for i in items]
        interests_map = await self.repo.list_quick_help_interests(req_ids)

        user_ids: list[uuid.UUID] = []
        for item in items:
            user_ids.append(item.requester_id)
            if item.accepted_helper_id:
                user_ids.append(item.accepted_helper_id)
            for intr in interests_map.get(item.id, []):
                user_ids.append(intr.helper_id)

        peers = await self.repo.get_peers_map(self._model_cls(), user_ids)

        output: list[QuickHelpPublic] = []
        for item in items:
            raw_interests = interests_map.get(item.id, [])
            is_owner = viewer_id is not None and item.requester_id == viewer_id
            visible_interests: list[QuickHelpInterestPublic] = []
            viewer_expressed = False
            for intr in raw_interests:
                if viewer_id is not None and intr.helper_id == viewer_id:
                    viewer_expressed = True
                if is_owner or (viewer_id is not None and intr.helper_id == viewer_id):
                    visible_interests.append(
                        QuickHelpInterestPublic(
                            id=intr.id,
                            request_id=intr.request_id,
                            helper_id=intr.helper_id,
                            helper=_to_peer_summary(peers.get(intr.helper_id)),
                            message=intr.message,
                            proposed_date=intr.proposed_date,
                            status=intr.status,  # type: ignore[arg-type]
                            created_at=intr.created_at,
                        )
                    )
            output.append(
                QuickHelpPublic(
                    id=item.id,
                    requester_id=item.requester_id,
                    requester=_to_peer_summary(peers.get(item.requester_id)),
                    skill_id=item.skill_id,
                    skill=SkillPublic.model_validate(item.skill),
                    title=item.title,
                    description=item.description,
                    difficulty_level=item.difficulty_level,  # type: ignore[arg-type]
                    preferred_format=item.preferred_format,  # type: ignore[arg-type]
                    preferred_date=item.preferred_date,
                    availability_notes=item.availability_notes,
                    attachment_url=item.attachment_url,
                    expires_at=item.expires_at,
                    status=item.status,  # type: ignore[arg-type]
                    credit_cost=item.credit_cost,
                    accepted_interest_id=item.accepted_interest_id,
                    accepted_helper_id=item.accepted_helper_id,
                    interests_count=len(raw_interests),
                    interests=visible_interests,
                    viewer_has_expressed_interest=viewer_expressed,
                    created_at=item.created_at,
                    updated_at=item.updated_at,
                )
            )
        return output

    async def _build_learning_request_public(
        self, items: list[LearningRequest]
    ) -> list[LearningRequestPublic]:
        if not items:
            return []
        user_ids: list[uuid.UUID] = []
        for item in items:
            user_ids.append(item.requester_id)
            user_ids.append(item.mentor_id)
        peers = await self.repo.get_peers_map(self._model_cls(), user_ids)

        return [
            LearningRequestPublic(
                id=item.id,
                requester_id=item.requester_id,
                mentor_id=item.mentor_id,
                requester=_to_peer_summary(peers.get(item.requester_id)),
                mentor=_to_peer_summary(peers.get(item.mentor_id)),
                skill_id=item.skill_id,
                skill=SkillPublic.model_validate(item.skill),
                quick_help_id=item.quick_help_id,
                skill_session_id=item.skill_session_id,
                title=item.title,
                description=item.description,
                difficulty_level=item.difficulty_level,  # type: ignore[arg-type]
                preferred_format=item.preferred_format,  # type: ignore[arg-type]
                preferred_date=item.preferred_date,
                scheduled_start=item.scheduled_start,
                session_duration_minutes=item.session_duration_minutes,
                meeting_link=item.meeting_link,
                status=item.status,  # type: ignore[arg-type]
                credit_cost=item.credit_cost,
                expires_at=item.expires_at,
                learner_confirmed_completion=item.learner_confirmed_completion,
                mentor_confirmed_completion=item.mentor_confirmed_completion,
                completion_requested_by=item.completion_requested_by,
                rejection_reason=item.rejection_reason,
                cancellation_reason=item.cancellation_reason,
                dispute_reason=item.dispute_reason,
                created_at=item.created_at,
                updated_at=item.updated_at,
            )
            for item in items
        ]

    # ================== Quick Help ==================

    async def create_quick_help(
        self, actor: Profile | User, payload: QuickHelpCreate
    ) -> QuickHelpPublic:
        _require_active_account(actor)
        now = datetime.now(UTC)
        if ensure_utc(payload.expires_at) <= now:
            raise BadRequestError("Request expiry must be in the future.")
        if payload.preferred_date and ensure_utc(payload.preferred_date) < now - timedelta(hours=1):
            raise BadRequestError("Preferred date cannot be in the past.")
        if payload.credit_cost > actor.credit_balance:
            raise BadRequestError("Insufficient credit balance for this request.")

        skill = await self.skills_repo.get_skill_by_id(payload.skill_id)
        if skill is None or not skill.is_active:
            raise NotFoundError("Selected skill not found or inactive.")

        await self.repo.expire_stale_quick_help()
        duplicate = await self.repo.find_duplicate_active_quick_help(
            requester_id=actor.id,
            skill_id=payload.skill_id,
            title=payload.title,
        )
        if duplicate is not None:
            raise ConflictError(
                "You already have an active Quick Help request with this title and skill."
            )

        req = QuickHelpRequest(
            requester_id=actor.id,
            skill_id=payload.skill_id,
            title=" ".join(payload.title.split()),
            description=payload.description.strip(),
            difficulty_level=payload.difficulty_level,
            preferred_format=payload.preferred_format,
            preferred_date=payload.preferred_date,
            availability_notes=payload.availability_notes.strip()
            if payload.availability_notes
            else None,
            attachment_url=payload.attachment_url,
            expires_at=ensure_utc(payload.expires_at),
            status="open",
            credit_cost=payload.credit_cost,
        )
        self.session.add(req)
        await self.session.flush()
        await self.repo.add_audit(
            entity_type="quick_help",
            entity_id=req.id,
            actor_id=actor.id,
            action="created",
            from_status=None,
            to_status="open",
            metadata={"skill_id": str(payload.skill_id), "credit_cost": payload.credit_cost},
        )
        await self.session.commit()
        await self.session.refresh(req)
        return (await self._build_quick_help_public([req], actor.id))[0]

    async def browse_quick_help(
        self,
        *,
        viewer: Profile | User | None,
        scope: str = "all",
        status: str | None = "open",
        skill_id: uuid.UUID | None = None,
        difficulty_level: str | None = None,
        preferred_format: str | None = None,
        q: str | None = None,
        page: int = 1,
        page_size: int = 12,
    ) -> PaginatedResponse[QuickHelpPublic]:
        items, total = await self.repo.list_quick_help(
            model_cls=self._model_cls(),
            viewer_id=viewer.id if viewer else None,
            scope=scope,
            status=status,
            skill_id=skill_id,
            difficulty_level=difficulty_level,
            preferred_format=preferred_format,
            q=q,
            page=page,
            page_size=page_size,
        )
        await self.session.commit()
        built = await self._build_quick_help_public(items, viewer.id if viewer else None)
        return PaginatedResponse[QuickHelpPublic](
            items=built,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=compute_total_pages(total, page_size),
        )

    async def update_quick_help(
        self, actor: Profile | User, request_id: uuid.UUID, payload: QuickHelpUpdate
    ) -> QuickHelpPublic:
        _require_active_account(actor)
        req = await self.repo.get_quick_help(request_id)
        if req is None:
            raise NotFoundError("Quick Help request not found.")
        if req.requester_id != actor.id:
            raise ForbiddenError("Only the requester can edit this Quick Help post.")
        if req.status != "open":
            raise BadRequestError("Only open Quick Help requests can be edited.")

        if payload.skill_id is not None:
            skill = await self.skills_repo.get_skill_by_id(payload.skill_id)
            if skill is None or not skill.is_active:
                raise NotFoundError("Selected skill not found or inactive.")
            req.skill_id = payload.skill_id
        if payload.title is not None:
            req.title = " ".join(payload.title.split())
        if payload.description is not None:
            req.description = payload.description.strip()
        if payload.difficulty_level is not None:
            req.difficulty_level = payload.difficulty_level
        if payload.preferred_format is not None:
            req.preferred_format = payload.preferred_format
        if payload.preferred_date is not None:
            req.preferred_date = payload.preferred_date
        if payload.availability_notes is not None:
            req.availability_notes = payload.availability_notes.strip() or None
        if payload.attachment_url is not None:
            req.attachment_url = payload.attachment_url
        if payload.expires_at is not None:
            if ensure_utc(payload.expires_at) <= datetime.now(UTC):
                raise BadRequestError("Expiry must be in the future.")
            req.expires_at = ensure_utc(payload.expires_at)

        await self.repo.add_audit(
            entity_type="quick_help",
            entity_id=req.id,
            actor_id=actor.id,
            action="edited",
            from_status=req.status,
            to_status=req.status,
        )
        await self.session.commit()
        await self.session.refresh(req)
        return (await self._build_quick_help_public([req], actor.id))[0]

    async def close_or_cancel_quick_help(
        self, actor: Profile | User, request_id: uuid.UUID, target_status: str
    ) -> QuickHelpPublic:
        _require_active_account(actor)
        req = await self.repo.get_quick_help(request_id)
        if req is None:
            raise NotFoundError("Quick Help request not found.")
        if req.requester_id != actor.id:
            raise ForbiddenError("Only the requester can close or cancel this request.")
        if req.status not in ("open", "in_progress"):
            raise BadRequestError(f"Cannot {target_status} a request with status '{req.status}'.")

        prev = req.status
        req.status = target_status
        await self.repo.add_audit(
            entity_type="quick_help",
            entity_id=req.id,
            actor_id=actor.id,
            action=target_status,
            from_status=prev,
            to_status=target_status,
        )
        if target_status == "cancelled" and req.accepted_helper_id:
            await self.repo.add_notification(
                user_id=req.accepted_helper_id,
                event_type="session_cancelled",
                title="Quick Help request cancelled",
                body=f"{actor.full_name} cancelled \"{req.title}\".",
                entity_type="quick_help",
                entity_id=req.id,
            )
        await self.session.commit()
        await self.session.refresh(req)
        return (await self._build_quick_help_public([req], actor.id))[0]

    async def express_interest(
        self, actor: Profile | User, request_id: uuid.UUID, payload: QuickHelpInterestCreate
    ) -> QuickHelpInterestPublic:
        _require_active_account(actor)
        await self.repo.expire_stale_quick_help()
        req = await self.repo.get_quick_help(request_id)
        if req is None:
            raise NotFoundError("Quick Help request not found.")
        if req.requester_id == actor.id:
            raise ForbiddenError("You cannot respond to or accept your own Quick Help request.")
        if req.status != "open":
            raise BadRequestError(f"This Quick Help request is {req.status}.")
        if ensure_utc(req.expires_at) <= datetime.now(UTC):
            req.status = "expired"
            await self.session.commit()
            raise BadRequestError("This Quick Help request has expired.")
        if await self.repo.are_blocked(actor.id, req.requester_id):
            raise ForbiddenError("You cannot interact with this student.")

        existing = await self.repo.get_interest_by_pair(request_id=req.id, helper_id=actor.id)
        if existing is not None:
            raise ConflictError("You have already expressed interest in this Quick Help request.")

        interest = QuickHelpInterest(
            request_id=req.id,
            helper_id=actor.id,
            message=payload.message.strip(),
            proposed_date=payload.proposed_date,
            status="pending",
        )
        self.session.add(interest)
        await self.session.flush()
        await self.repo.add_audit(
            entity_type="quick_help",
            entity_id=req.id,
            actor_id=actor.id,
            action="interest_expressed",
            from_status="open",
            to_status="open",
            metadata={"interest_id": str(interest.id)},
        )
        await self.repo.add_notification(
            user_id=req.requester_id,
            event_type="request_received",
            title="New peer offer to help",
            body=f"{actor.full_name} offered to help with \"{req.title}\".",
            entity_type="quick_help",
            entity_id=req.id,
        )
        await self.session.commit()
        return QuickHelpInterestPublic(
            id=interest.id,
            request_id=interest.request_id,
            helper_id=interest.helper_id,
            helper=_to_peer_summary(actor),
            message=interest.message,
            proposed_date=interest.proposed_date,
            status="pending",
            created_at=interest.created_at,
        )

    async def respond_to_interest(
        self,
        actor: Profile | User,
        request_id: uuid.UUID,
        interest_id: uuid.UUID,
        payload: QuickHelpInterestRespond,
    ) -> QuickHelpPublic:
        _require_active_account(actor)
        await self.repo.expire_stale_quick_help()
        req = await self.repo.get_quick_help(request_id)
        if req is None:
            raise NotFoundError("Quick Help request not found.")
        if req.requester_id != actor.id:
            raise ForbiddenError("Only the requester can accept or reject helper responses.")
        if req.status != "open":
            raise BadRequestError(f"Request is no longer open (current status: {req.status}).")

        interest = await self.repo.get_interest(interest_id)
        if interest is None or interest.request_id != req.id:
            raise NotFoundError("Helper interest not found.")
        if interest.status != "pending":
            raise BadRequestError("This response has already been processed.")

        helper = await self._get_account(interest.helper_id)
        if helper is None or not helper.is_active or helper.is_suspended:
            raise BadRequestError("Helper account is inactive or suspended.")

        if payload.action == "accept":
            if req.credit_cost > actor.credit_balance:
                raise BadRequestError("Insufficient credit balance to accept this help session.")

            existing_lr = await self.repo.find_duplicate_active_learning_request(
                requester_id=actor.id,
                mentor_id=helper.id,
                skill_id=req.skill_id,
            )
            if existing_lr is not None:
                raise ConflictError(
                    "You already have an active learning request with this helper for this skill."
                )

            interest.status = "accepted"
            req.status = "in_progress"
            req.accepted_interest_id = interest.id
            req.accepted_helper_id = helper.id

            # Reject remaining pending responses cleanly
            grouped = await self.repo.list_quick_help_interests([req.id])
            for other in grouped.get(req.id, []):
                if other.id != interest.id and other.status == "pending":
                    other.status = "rejected"
                    await self.repo.add_notification(
                        user_id=other.helper_id,
                        event_type="request_rejected",
                        title="Quick Help response declined",
                        body=f"{actor.full_name} selected another peer for \"{req.title}\".",
                        entity_type="quick_help",
                        entity_id=req.id,
                    )

            # Create linked LearningRequest ready for scheduling & completion
            lr = LearningRequest(
                requester_id=actor.id,
                mentor_id=helper.id,
                skill_id=req.skill_id,
                quick_help_id=req.id,
                title=req.title,
                description=req.description,
                difficulty_level=req.difficulty_level,
                preferred_format=req.preferred_format,
                preferred_date=interest.proposed_date or req.preferred_date,
                status="accepted",
                credit_cost=req.credit_cost,
                expires_at=ensure_utc(req.expires_at),
            )
            self.session.add(lr)
            await self.session.flush()

            await self.repo.add_audit(
                entity_type="quick_help",
                entity_id=req.id,
                actor_id=actor.id,
                action="interest_accepted",
                from_status="open",
                to_status="in_progress",
                metadata={"helper_id": str(helper.id), "learning_request_id": str(lr.id)},
            )
            await self.repo.add_audit(
                entity_type="learning_request",
                entity_id=lr.id,
                actor_id=actor.id,
                action="created_from_quick_help",
                from_status=None,
                to_status="accepted",
                metadata={"quick_help_id": str(req.id)},
            )
            await self.repo.add_notification(
                user_id=helper.id,
                event_type="request_accepted",
                title="Your Quick Help offer was accepted",
                body=f"{actor.full_name} accepted your offer for \"{req.title}\".",
                entity_type="learning_request",
                entity_id=lr.id,
            )
        else:
            interest.status = "rejected"
            await self.repo.add_audit(
                entity_type="quick_help",
                entity_id=req.id,
                actor_id=actor.id,
                action="interest_rejected",
                from_status="open",
                to_status="open",
                metadata={"interest_id": str(interest.id)},
            )
            await self.repo.add_notification(
                user_id=helper.id,
                event_type="request_rejected",
                title="Quick Help response declined",
                body=f"{actor.full_name} declined your offer for \"{req.title}\".",
                entity_type="quick_help",
                entity_id=req.id,
            )

        await self.session.commit()
        await self.session.refresh(req)
        return (await self._build_quick_help_public([req], actor.id))[0]

    async def report_target(
        self,
        actor: Profile | User,
        *,
        target_type: str,
        target_id: uuid.UUID,
        payload: ContentReportCreate,
    ) -> ContentReportPublic:
        _require_active_account(actor)
        if target_type == "quick_help":
            target = await self.repo.get_quick_help(target_id)
            if target is None:
                raise NotFoundError("Quick Help request not found.")
        elif target_type == "learning_request":
            target = await self.repo.get_learning_request(target_id)
            if target is None:
                raise NotFoundError("Learning request not found.")
        elif target_type == "user":
            if target_id == actor.id:
                raise BadRequestError("You cannot report your own account.")
            target_account = await self.session.get(self._model_cls(), target_id)
            if target_account is None:
                raise NotFoundError("Reported student account not found.")
        elif target_type == "message":
            from app.models.messaging import Conversation, Message

            msg = await self.session.get(Message, target_id)
            if msg is None:
                raise NotFoundError("Message not found.")
            conv = await self.session.get(Conversation, msg.conversation_id)
            if conv is None or actor.id not in (conv.participant_a_id, conv.participant_b_id):
                raise ForbiddenError("Only conversation participants can report this message.")
            if msg.sender_id == actor.id:
                raise BadRequestError("You cannot report your own message.")
        else:
            raise BadRequestError("Unsupported report target.")

        report = await self.repo.create_report(
            reporter_id=actor.id,
            target_type=target_type,
            target_id=target_id,
            reason=payload.reason,
            details=payload.details,
        )
        await self.repo.add_audit(
            entity_type=target_type,
            entity_id=target_id,
            actor_id=actor.id,
            action="reported",
            from_status=None,
            to_status=None,
            metadata={"report_id": str(report.id), "reason": report.reason},
        )
        await self.session.commit()
        return ContentReportPublic.model_validate(report)

    # ================== Learning Requests ==================

    async def create_learning_request(
        self, actor: Profile | User, payload: LearningRequestCreate
    ) -> LearningRequestPublic:
        _require_active_account(actor)
        if payload.mentor_id == actor.id:
            raise BadRequestError("You cannot send a learning request to yourself.")

        mentor = await self._get_account(payload.mentor_id)
        if mentor is None or not mentor.is_active or mentor.is_suspended:
            raise NotFoundError("Selected student mentor is unavailable or suspended.")
        if await self.repo.are_blocked(actor.id, mentor.id):
            raise ForbiddenError("You cannot request a session with a blocked user.")

        skill = await self.skills_repo.get_skill_by_id(payload.skill_id)
        if skill is None or not skill.is_active:
            raise NotFoundError("Selected skill not found or inactive.")

        from app.services.wallet_service import WalletService

        wallet_svc = WalletService(self.session)
        policy = await wallet_svc.get_or_init_policy()
        # Server-authoritative policy determines session credit cost (never trust client value).
        authoritative_cost = policy.learn_credits_per_session
        await wallet_svc.check_available_balance(actor.id, authoritative_cost)

        now = datetime.now(UTC)
        expires_at = (
            ensure_utc(payload.expires_at)
            if payload.expires_at is not None
            else now + timedelta(days=7)
        )
        if expires_at <= now:
            raise BadRequestError("Expiry must be in the future.")

        await self.repo.expire_stale_learning_requests()
        dup = await self.repo.find_duplicate_active_learning_request(
            requester_id=actor.id,
            mentor_id=mentor.id,
            skill_id=payload.skill_id,
        )
        if dup is not None:
            raise ConflictError(
                "You already have an active learning request with this mentor for this skill."
            )

        req = LearningRequest(
            requester_id=actor.id,
            mentor_id=mentor.id,
            skill_id=payload.skill_id,
            title=" ".join(payload.title.split()),
            description=payload.description.strip(),
            difficulty_level=payload.difficulty_level,
            preferred_format=payload.preferred_format,
            preferred_date=payload.preferred_date,
            credit_cost=authoritative_cost,
            expires_at=expires_at,
            status="pending",
        )
        self.session.add(req)
        await self.session.flush()

        await self.repo.add_audit(
            entity_type="learning_request",
            entity_id=req.id,
            actor_id=actor.id,
            action="created",
            from_status=None,
            to_status="pending",
            metadata={"mentor_id": str(mentor.id), "credit_cost": authoritative_cost},
        )
        await self.repo.add_notification(
            user_id=mentor.id,
            event_type="request_received",
            title="New learning session request",
            body=f"{actor.full_name} requested a session on {skill.name}: \"{req.title}\".",
            entity_type="learning_request",
            entity_id=req.id,
        )
        await self.session.commit()
        await self.session.refresh(req)
        return (await self._build_learning_request_public([req]))[0]

    async def list_learning_requests(
        self,
        actor: Profile | User,
        *,
        box: str = "all",
        status: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedResponse[LearningRequestPublic]:
        items, total = await self.repo.list_learning_requests(
            user_id=actor.id, box=box, status=status, page=page, page_size=page_size
        )
        await self.session.commit()
        built = await self._build_learning_request_public(items)
        return PaginatedResponse[LearningRequestPublic](
            items=built,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=compute_total_pages(total, page_size),
        )

    async def accept_learning_request(
        self, actor: Profile | User, request_id: uuid.UUID
    ) -> LearningRequestPublic:
        _require_active_account(actor)
        req = await self.repo.get_learning_request(request_id)
        if req is None:
            raise NotFoundError("Learning request not found.")
        if req.requester_id == actor.id:
            raise ForbiddenError("Students cannot accept their own requests.")
        if req.mentor_id != actor.id:
            raise ForbiddenError("Only the requested mentor can accept this request.")
        if req.status != "pending":
            raise BadRequestError(f"Cannot accept a request with status '{req.status}'.")
        if ensure_utc(req.expires_at) <= datetime.now(UTC):
            req.status = "expired"
            await self.repo.add_audit(
                entity_type="learning_request",
                entity_id=req.id,
                actor_id=None,
                action="expired",
                from_status="pending",
                to_status="expired",
            )
            await self.session.commit()
            raise BadRequestError("This learning request has expired.")

        requester = await self._get_account(req.requester_id)
        if requester is None or not requester.is_active or requester.is_suspended:
            raise BadRequestError("Requester account is inactive or suspended.")
        if await self.repo.are_blocked(actor.id, requester.id):
            raise ForbiddenError("Cannot accept a request from a blocked user.")

        from app.services.wallet_service import WalletService

        async with WalletService.lock_for(req.requester_id):
            wallet_svc = WalletService(self.session)
            await wallet_svc.place_hold(
                learner_id=req.requester_id,
                amount=req.credit_cost,
                reference_session_id=req.skill_session_id,
                reference_request_id=req.id,
                description=f"Hold for learning request: {req.title}",
                idempotency_key=f"hold:lr:{req.id}",
                actor_id=actor.id,
            )

            req.status = "accepted"
            await self.repo.add_audit(
                entity_type="learning_request",
                entity_id=req.id,
                actor_id=actor.id,
                action="accepted",
                from_status="pending",
                to_status="accepted",
            )
            await self.repo.add_notification(
                user_id=req.requester_id,
                event_type="request_accepted",
                title="Learning request accepted",
                body=f"{actor.full_name} accepted your learning request \"{req.title}\".",
                entity_type="learning_request",
                entity_id=req.id,
            )
            await self.session.commit()
        await self.session.refresh(req)
        return (await self._build_learning_request_public([req]))[0]

    async def reject_learning_request(
        self, actor: Profile | User, request_id: uuid.UUID, payload: LearningRequestReject
    ) -> LearningRequestPublic:
        _require_active_account(actor)
        req = await self.repo.get_learning_request(request_id)
        if req is None:
            raise NotFoundError("Learning request not found.")
        if req.mentor_id != actor.id:
            raise ForbiddenError("Only the requested mentor can reject this request.")
        if req.status != "pending":
            raise BadRequestError(f"Cannot reject a request with status '{req.status}'.")

        req.status = "rejected"
        req.rejection_reason = payload.reason.strip() if payload.reason else None
        await self.repo.add_audit(
            entity_type="learning_request",
            entity_id=req.id,
            actor_id=actor.id,
            action="rejected",
            from_status="pending",
            to_status="rejected",
            metadata={"reason": req.rejection_reason},
        )
        await self.repo.add_notification(
            user_id=req.requester_id,
            event_type="request_rejected",
            title="Learning request declined",
            body=f"{actor.full_name} declined your learning request \"{req.title}\".",
            entity_type="learning_request",
            entity_id=req.id,
        )
        await self.session.commit()
        await self.session.refresh(req)
        return (await self._build_learning_request_public([req]))[0]

    async def schedule_learning_request(
        self, actor: Profile | User, request_id: uuid.UUID, payload: LearningRequestSchedule
    ) -> LearningRequestPublic:
        _require_active_account(actor)
        req = await self.repo.get_learning_request(request_id)
        if req is None:
            raise NotFoundError("Learning request not found.")
        if actor.id not in (req.requester_id, req.mentor_id):
            raise ForbiddenError("Only session participants can schedule this request.")
        if req.status not in ("accepted", "scheduled"):
            raise BadRequestError(
                "Learning request must be accepted before a session can be scheduled."
            )
        scheduled_at = ensure_utc(payload.scheduled_start)
        if scheduled_at <= datetime.now(UTC):
            raise BadRequestError("Scheduled session start time must be in the future.")

        prev_status = req.status
        req.scheduled_start = scheduled_at
        req.session_duration_minutes = payload.session_duration_minutes
        req.meeting_link = payload.meeting_link
        req.status = "scheduled"

        if req.skill_session_id is None:
            from app.services.session_service import SessionService

            sess_svc = SessionService(self.session)
            end_at = scheduled_at + timedelta(minutes=payload.session_duration_minutes)
            await sess_svc._assert_no_overlap(
                mentor_id=req.mentor_id,
                learner_id=req.requester_id,
                start_utc=scheduled_at,
                end_utc=end_at,
            )
            skill_session = SkillSession(
                mentor_id=req.mentor_id,
                learner_id=req.requester_id,
                skill_id=req.skill_id,
                learning_request_id=req.id,
                title=req.title,
                agenda=req.description,
                duration_minutes=payload.session_duration_minutes,
                session_format="online",
                meeting_link=payload.meeting_link,
                status="scheduled",
                scheduled_start=scheduled_at,
                scheduled_end=end_at,
                credit_cost=req.credit_cost,
            )
            self.session.add(skill_session)
            await self.session.flush()
            req.skill_session_id = skill_session.id
            await sess_svc._ensure_session_conversation(skill_session)

            from app.services.wallet_service import WalletService

            await WalletService(self.session).attach_session_to_request_hold(
                request_id=req.id, session_id=skill_session.id
            )

        counterpart_id = req.requester_id if actor.id == req.mentor_id else req.mentor_id
        await self.repo.add_audit(
            entity_type="learning_request",
            entity_id=req.id,
            actor_id=actor.id,
            action="scheduled",
            from_status=prev_status,
            to_status="scheduled",
            metadata={"scheduled_start": scheduled_at.isoformat()},
        )
        await self.repo.add_notification(
            user_id=counterpart_id,
            event_type="session_scheduled",
            title="Learning session scheduled",
            body=(
                f"{actor.full_name} scheduled \"{req.title}\" for "
                f"{scheduled_at.strftime('%d %b %Y %H:%M UTC')}."
            ),
            entity_type="learning_request",
            entity_id=req.id,
        )
        await self.session.commit()
        await self.session.refresh(req)
        return (await self._build_learning_request_public([req]))[0]

    async def confirm_learning_completion(
        self, actor: Profile | User, request_id: uuid.UUID
    ) -> LearningRequestPublic:
        _require_active_account(actor)
        req = await self.repo.get_learning_request(request_id)
        if req is None:
            raise NotFoundError("Learning request not found.")
        if actor.id not in (req.requester_id, req.mentor_id):
            raise ForbiddenError("Only session participants can confirm completion.")
        if req.status != "scheduled":
            raise BadRequestError(
                "Only scheduled learning sessions can be confirmed for completion."
            )

        if actor.id == req.requester_id:
            if req.learner_confirmed_completion:
                raise BadRequestError("You have already confirmed completion.")
            req.learner_confirmed_completion = True
        else:
            if req.mentor_confirmed_completion:
                raise BadRequestError("You have already confirmed completion.")
            req.mentor_confirmed_completion = True

        if req.completion_requested_by is None:
            req.completion_requested_by = actor.id

        counterpart_id = req.mentor_id if actor.id == req.requester_id else req.requester_id
        both_confirmed = req.learner_confirmed_completion and req.mentor_confirmed_completion

        if not both_confirmed:
            await self.repo.add_audit(
                entity_type="learning_request",
                entity_id=req.id,
                actor_id=actor.id,
                action="completion_confirmed_partial",
                from_status="scheduled",
                to_status="scheduled",
            )
            await self.repo.add_notification(
                user_id=counterpart_id,
                event_type="session_confirmation_required",
                title="Session requires your confirmation",
                body=(
                    f"{actor.full_name} marked \"{req.title}\" as complete. "
                    "Please confirm completion."
                ),
                entity_type="learning_request",
                entity_id=req.id,
            )
        else:
            from app.services.wallet_service import WalletService

            wallet_svc = WalletService(self.session)
            policy = await wallet_svc.get_or_init_policy()
            await wallet_svc.settle_hold(
                learner_id=req.requester_id,
                mentor_id=req.mentor_id,
                earn_amount=policy.teach_credits_per_session,
                reference_session_id=req.skill_session_id,
                reference_request_id=req.id,
                description=req.title,
                idempotency_key=f"settle:lr:{req.id}",
                actor_id=actor.id,
            )

            req.status = "completed"
            if req.skill_session_id:
                skill_session = await self.session.get(SkillSession, req.skill_session_id)
                if skill_session is not None:
                    skill_session.status = "completed"
                    skill_session.completed_at = datetime.now(UTC)
                    skill_session.learner_completed = True
                    skill_session.mentor_completed = True

            if req.quick_help_id:
                qh = await self.repo.get_quick_help(req.quick_help_id)
                if qh is not None and qh.status == "in_progress":
                    qh.status = "closed"

            await self.repo.add_audit(
                entity_type="learning_request",
                entity_id=req.id,
                actor_id=actor.id,
                action="completed",
                from_status="scheduled",
                to_status="completed",
                metadata={"credit_cost_settled": req.credit_cost},
            )

            from app.services.reputation_service import ReputationService

            rep_svc = ReputationService(self.session)
            await rep_svc.evaluate_and_award_badges(req.mentor_id)
            await rep_svc.evaluate_and_award_badges(req.requester_id)

        await self.session.commit()
        await self.session.refresh(req)
        return (await self._build_learning_request_public([req]))[0]

    async def cancel_learning_request(
        self, actor: Profile | User, request_id: uuid.UUID, payload: LearningRequestCancel
    ) -> LearningRequestPublic:
        _require_active_account(actor)
        req = await self.repo.get_learning_request(request_id)
        if req is None:
            raise NotFoundError("Learning request not found.")
        if actor.id not in (req.requester_id, req.mentor_id):
            raise ForbiddenError("Only session participants can cancel this request.")
        if req.status not in ("pending", "accepted", "scheduled"):
            raise BadRequestError(f"Cannot cancel a request with status '{req.status}'.")

        prev = req.status
        req.status = "cancelled"
        req.cancellation_reason = payload.reason.strip() if payload.reason else None

        if req.skill_session_id:
            skill_session = await self.session.get(SkillSession, req.skill_session_id)
            if skill_session is not None:
                skill_session.status = "cancelled"

        if prev in ("accepted", "scheduled"):
            from app.services.wallet_service import WalletService

            await WalletService(self.session).release_hold(
                learner_id=req.requester_id,
                reference_session_id=req.skill_session_id,
                reference_request_id=req.id,
                description=f"Hold released on cancellation: {req.title}",
                idempotency_key=f"release:lr:{req.id}",
                actor_id=actor.id,
            )

        counterpart_id = req.mentor_id if actor.id == req.requester_id else req.requester_id
        await self.repo.add_audit(
            entity_type="learning_request",
            entity_id=req.id,
            actor_id=actor.id,
            action="cancelled",
            from_status=prev,
            to_status="cancelled",
            metadata={"reason": req.cancellation_reason},
        )
        await self.repo.add_notification(
            user_id=counterpart_id,
            event_type="session_cancelled",
            title="Learning session cancelled",
            body=f"{actor.full_name} cancelled \"{req.title}\".",
            entity_type="learning_request",
            entity_id=req.id,
        )
        await self.session.commit()
        await self.session.refresh(req)
        return (await self._build_learning_request_public([req]))[0]

    async def dispute_learning_request(
        self, actor: Profile | User, request_id: uuid.UUID, payload: LearningRequestDispute
    ) -> LearningRequestPublic:
        _require_active_account(actor)
        req = await self.repo.get_learning_request(request_id)
        if req is None:
            raise NotFoundError("Learning request not found.")
        if actor.id not in (req.requester_id, req.mentor_id):
            raise ForbiddenError("Only session participants can dispute this request.")
        if req.status not in ("accepted", "scheduled", "completed"):
            raise BadRequestError(f"Cannot raise a dispute in status '{req.status}'.")

        prev = req.status
        req.status = "disputed"
        req.dispute_reason = payload.reason.strip()
        against_id = req.mentor_id if actor.id == req.requester_id else req.requester_id

        from app.services.wallet_service import WalletService

        await WalletService(self.session).freeze_for_dispute(
            learner_id=req.requester_id,
            against_user_id=against_id,
            opened_by=actor.id,
            reference_session_id=req.skill_session_id,
            reference_request_id=req.id,
            reason=req.dispute_reason,
        )
        await self.repo.add_audit(
            entity_type="learning_request",
            entity_id=req.id,
            actor_id=actor.id,
            action="disputed",
            from_status=prev,
            to_status="disputed",
            metadata={"reason": req.dispute_reason},
        )
        await self.session.commit()
        await self.session.refresh(req)
        return (await self._build_learning_request_public([req]))[0]

    async def list_audit_history(
        self,
        actor: Profile | User,
        *,
        entity_type: str,
        entity_id: uuid.UUID,
    ) -> list[AuditLogPublic]:
        is_mod = actor.role in (UserRole.ADMIN.value, UserRole.MODERATOR.value)
        if entity_type == "quick_help":
            qh = await self.repo.get_quick_help(entity_id)
            if qh is None:
                raise NotFoundError("Quick Help request not found.")
            if not is_mod and actor.id not in (qh.requester_id, qh.accepted_helper_id):
                raise ForbiddenError("Only request participants can view this audit trail.")
        elif entity_type == "learning_request":
            lr = await self.repo.get_learning_request(entity_id)
            if lr is None:
                raise NotFoundError("Learning request not found.")
            if not is_mod and actor.id not in (lr.requester_id, lr.mentor_id):
                raise ForbiddenError("Only request participants can view this audit trail.")
        else:
            raise BadRequestError("Unsupported entity type.")

        rows = await self.repo.list_audits(entity_type, entity_id)
        return [AuditLogPublic.model_validate(r) for r in rows]

    # ================== Notifications ==================

    async def list_notifications(
        self,
        actor: Profile | User,
        *,
        unread_only: bool = False,
        page: int = 1,
        page_size: int = 20,
    ) -> NotificationListResponse:
        items, unread_count, total = await self.repo.list_notifications(
            user_id=actor.id,
            unread_only=unread_only,
            page=page,
            page_size=page_size,
        )
        return NotificationListResponse(
            items=[NotificationPublic.model_validate(i) for i in items],
            unread_count=unread_count,
            total=total,
            page=page,
            page_size=page_size,
        )

    async def mark_notification_read(
        self, actor: Profile | User, notification_id: uuid.UUID
    ) -> NotificationPublic:
        notif = await self.repo.mark_notification_read(
            user_id=actor.id, notification_id=notification_id
        )
        if notif is None:
            raise NotFoundError("Notification not found.")
        await self.session.commit()
        return NotificationPublic.model_validate(notif)

    async def mark_all_notifications_read(self, actor: Profile | User) -> int:
        updated = await self.repo.mark_all_notifications_read(user_id=actor.id)
        await self.session.commit()
        return updated
