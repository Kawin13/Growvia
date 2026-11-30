"""Learning session scheduling, overlap prevention, completion, credit settlement & reviews."""
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.models.messaging import Conversation
from app.models.profile import Profile
from app.models.requests import LearningRequest
from app.models.safety import SkillSession
from app.models.user import User
from app.repositories.request_repository import RequestRepository, ensure_utc
from app.repositories.skill_repository import SkillRepository
from app.schemas.common import PaginatedResponse
from app.schemas.requests import PeerSummary
from app.schemas.sessions_messaging import (
    LearningSessionPublic,
    SessionCreate,
    SessionDisputePayload,
    SessionReasonPayload,
    SessionReschedule,
    SessionReviewCreate,
    SessionReviewPublic,
)
from app.schemas.skill import SkillPublic
from app.utils.pagination import compute_total_pages


def _require_active(account: Profile | User, label: str = "Account") -> None:
    if not account.is_active or account.is_suspended:
        raise ForbiddenError(f"{label} is inactive or suspended.")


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


class SessionService:
    """Manages timezone-aware session scheduling, conflicts, confirmations, credits & reviews."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = RequestRepository(session)
        self.skills_repo = SkillRepository(session)

    def _model_cls(self) -> type[Profile] | type[User]:
        return Profile if get_settings().SUPABASE_URL else User

    async def _get_account(self, user_id: uuid.UUID) -> Profile | User | None:
        peers = await self.repo.get_peers_map(self._model_cls(), [user_id])
        return peers.get(user_id)

    async def _assert_no_overlap(
        self,
        *,
        mentor_id: uuid.UUID,
        learner_id: uuid.UUID,
        start_utc: datetime,
        end_utc: datetime,
        exclude_session_id: uuid.UUID | None = None,
    ) -> None:
        """Prevent overlapping confirmed/scheduled sessions for either participant."""
        stmt = select(SkillSession).where(
            SkillSession.status.in_(("confirmed", "scheduled")),
            or_(
                SkillSession.mentor_id.in_((mentor_id, learner_id)),
                SkillSession.learner_id.in_((mentor_id, learner_id)),
            ),
            SkillSession.scheduled_start.is_not(None),
        )
        if exclude_session_id is not None:
            stmt = stmt.where(SkillSession.id != exclude_session_id)

        existing = (await self.session.execute(stmt)).scalars().all()
        for sess in existing:
            if sess.scheduled_start is None:
                continue
            ex_start = ensure_utc(sess.scheduled_start)
            ex_end = (
                ensure_utc(sess.scheduled_end)
                if sess.scheduled_end is not None
                else ex_start + timedelta(minutes=sess.duration_minutes or 60)
            )
            if ex_start < end_utc and ex_end > start_utc:
                raise ConflictError(
                    "This time slot overlaps with an existing confirmed or scheduled session."
                )

    async def _get_session_or_404(self, session_id: uuid.UUID) -> SkillSession:
        sess = (
            await self.session.execute(select(SkillSession).where(SkillSession.id == session_id))
        ).scalar_one_or_none()
        if sess is None:
            raise NotFoundError("Learning session not found.")
        return sess

    async def _ensure_session_conversation(self, sess: SkillSession) -> Conversation:
        existing = (
            await self.session.execute(
                select(Conversation).where(Conversation.session_id == sess.id)
            )
        ).scalar_one_or_none()
        if existing is not None:
            return existing
        conv = Conversation(
            kind="session",
            participant_a_id=sess.learner_id,
            participant_b_id=sess.mentor_id,
            session_id=sess.id,
        )
        self.session.add(conv)
        await self.session.flush()
        return conv

    async def _build_public_list(self, rows: list[SkillSession]) -> list[LearningSessionPublic]:
        if not rows:
            return []
        user_ids: list[uuid.UUID] = []
        session_ids: list[uuid.UUID] = []
        for row in rows:
            user_ids.extend([row.mentor_id, row.learner_id])
            session_ids.append(row.id)

        peers = await self.repo.get_peers_map(self._model_cls(), user_ids)
        convs = (
            await self.session.execute(
                select(Conversation).where(Conversation.session_id.in_(set(session_ids)))
            )
        ).scalars().all()
        conv_by_session = {c.session_id: c.id for c in convs if c.session_id is not None}

        return [
            LearningSessionPublic(
                id=row.id,
                mentor_id=row.mentor_id,
                learner_id=row.learner_id,
                mentor=_to_peer(peers.get(row.mentor_id)),
                learner=_to_peer(peers.get(row.learner_id)),
                skill_id=row.skill_id,
                skill=SkillPublic.model_validate(row.skill) if row.skill else None,
                learning_request_id=row.learning_request_id,
                title=row.title,
                agenda=row.agenda,
                duration_minutes=row.duration_minutes,
                session_format=row.session_format,  # type: ignore[arg-type]
                meeting_link=row.meeting_link,
                location=row.location,
                status=row.status,  # type: ignore[arg-type]
                scheduled_start=row.scheduled_start,
                scheduled_end=row.scheduled_end,
                completed_at=row.completed_at,
                learner_availability_confirmed=row.learner_availability_confirmed,
                mentor_availability_confirmed=row.mentor_availability_confirmed,
                learner_completed=row.learner_completed,
                mentor_completed=row.mentor_completed,
                credit_cost=row.credit_cost,
                cancellation_reason=row.cancellation_reason,
                dispute_reason=row.dispute_reason,
                conversation_id=conv_by_session.get(row.id),
                created_at=row.created_at,
                updated_at=row.updated_at,
            )
            for row in rows
        ]

    async def create_session(
        self, actor: Profile | User, payload: SessionCreate
    ) -> LearningSessionPublic:
        _require_active(actor)
        if payload.mentor_id == actor.id:
            raise BadRequestError("You cannot schedule a learning session with yourself.")

        mentor = await self._get_account(payload.mentor_id)
        if mentor is None or not mentor.is_active or mentor.is_suspended:
            raise NotFoundError("Selected mentor is inactive or suspended.")
        if await self.repo.are_blocked(actor.id, mentor.id):
            raise ForbiddenError("Cannot schedule a session with a blocked user.")

        if payload.skill_id is not None:
            skill = await self.skills_repo.get_skill_by_id(payload.skill_id)
            if skill is None or not skill.is_active:
                raise NotFoundError("Selected skill not found or inactive.")

        from app.services.wallet_service import WalletService

        wallet_svc = WalletService(self.session)
        policy = await wallet_svc.get_or_init_policy()
        # Server-authoritative policy determines session credit cost (never trust client value).
        authoritative_cost = policy.learn_credits_per_session
        await wallet_svc.check_available_balance(actor.id, authoritative_cost)

        start_utc = ensure_utc(payload.scheduled_start)
        if start_utc <= datetime.now(UTC):
            raise BadRequestError("Session start time must be in the future.")
        end_utc = start_utc + timedelta(minutes=payload.duration_minutes)

        if (
            payload.session_format == "in_person"
            and not (payload.location and payload.location.strip())
        ):
            raise BadRequestError("Location is required for in-person sessions.")

        await self._assert_no_overlap(
            mentor_id=mentor.id,
            learner_id=actor.id,
            start_utc=start_utc,
            end_utc=end_utc,
        )

        sess = SkillSession(
            mentor_id=mentor.id,
            learner_id=actor.id,
            skill_id=payload.skill_id,
            learning_request_id=payload.learning_request_id,
            title=" ".join(payload.title.split()),
            agenda=payload.agenda.strip(),
            duration_minutes=payload.duration_minutes,
            session_format=payload.session_format,
            meeting_link=payload.meeting_link,
            location=payload.location.strip() if payload.location else None,
            status="requested",
            scheduled_start=start_utc,
            scheduled_end=end_utc,
            learner_availability_confirmed=True,
            mentor_availability_confirmed=False,
            credit_cost=authoritative_cost,
        )
        self.session.add(sess)
        await self.session.flush()
        await self._ensure_session_conversation(sess)

        await self.repo.add_audit(
            entity_type="skill_session",
            entity_id=sess.id,
            actor_id=actor.id,
            action="created",
            from_status=None,
            to_status="requested",
            metadata={
                "scheduled_start": start_utc.isoformat(),
                "duration": payload.duration_minutes,
            },
        )
        await self.repo.add_notification(
            user_id=mentor.id,
            event_type="session_request",
            title="New session scheduling request",
            body=(
                f"{actor.full_name} proposed \"{sess.title}\" at "
                f"{start_utc.strftime('%d %b %Y %H:%M UTC')}."
            ),
            entity_type="skill_session",
            entity_id=sess.id,
        )
        await self.session.commit()
        await self.session.refresh(sess)
        return (await self._build_public_list([sess]))[0]

    async def list_sessions(
        self,
        actor: Profile | User,
        *,
        status: str | None = None,
        role: str = "all",
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedResponse[LearningSessionPublic]:
        from sqlalchemy import func

        stmt = select(SkillSession)
        if role == "mentor":
            stmt = stmt.where(SkillSession.mentor_id == actor.id)
        elif role == "learner":
            stmt = stmt.where(SkillSession.learner_id == actor.id)
        else:
            stmt = stmt.where(
                or_(SkillSession.mentor_id == actor.id, SkillSession.learner_id == actor.id)
            )
        if status and status != "all":
            stmt = stmt.where(SkillSession.status == status)

        total = int(
            (await self.session.execute(select(func.count()).select_from(stmt.subquery())))
            .scalar_one()
        )
        rows = list(
            (
                await self.session.execute(
                    stmt.order_by(
                        SkillSession.scheduled_start.desc(), SkillSession.created_at.desc()
                    )
                    .offset((page - 1) * page_size)
                    .limit(page_size)
                )
            )
            .scalars()
            .all()
        )
        built = await self._build_public_list(rows)
        return PaginatedResponse[LearningSessionPublic](
            items=built,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=compute_total_pages(total, page_size),
        )

    async def get_session(
        self, actor: Profile | User, session_id: uuid.UUID
    ) -> LearningSessionPublic:
        sess = await self._get_session_or_404(session_id)
        if actor.id not in (sess.mentor_id, sess.learner_id):
            raise ForbiddenError("Only session participants can view this session.")
        return (await self._build_public_list([sess]))[0]

    async def confirm_availability(
        self, actor: Profile | User, session_id: uuid.UUID
    ) -> LearningSessionPublic:
        _require_active(actor)
        sess = await self._get_session_or_404(session_id)
        if actor.id not in (sess.mentor_id, sess.learner_id):
            raise ForbiddenError("Only participants can confirm availability.")
        if sess.status not in ("requested", "scheduled", "confirmed"):
            raise BadRequestError(f"Cannot confirm availability in status '{sess.status}'.")

        learner = await self._get_account(sess.learner_id)
        mentor = await self._get_account(sess.mentor_id)
        if (
            learner is None
            or mentor is None
            or not learner.is_active
            or learner.is_suspended
            or not mentor.is_active
            or mentor.is_suspended
        ):
            raise ForbiddenError("A participant account is inactive or suspended.")
        if await self.repo.are_blocked(learner.id, mentor.id):
            raise ForbiddenError("Participants are blocked.")

        if sess.scheduled_start is not None:
            start_utc = ensure_utc(sess.scheduled_start)
            end_utc = (
                ensure_utc(sess.scheduled_end)
                if sess.scheduled_end is not None
                else start_utc + timedelta(minutes=sess.duration_minutes or 60)
            )
            await self._assert_no_overlap(
                mentor_id=sess.mentor_id,
                learner_id=sess.learner_id,
                start_utc=start_utc,
                end_utc=end_utc,
                exclude_session_id=sess.id,
            )

        from app.services.wallet_service import WalletService

        async with WalletService.lock_for(sess.learner_id):
            prev_status = sess.status
            if actor.id == sess.learner_id:
                sess.learner_availability_confirmed = True
            else:
                sess.mentor_availability_confirmed = True

            if sess.learner_availability_confirmed and sess.mentor_availability_confirmed:
                sess.status = "confirmed"
                if sess.learning_request_id is None:
                    await WalletService(self.session).place_hold(
                        learner_id=sess.learner_id,
                        amount=sess.credit_cost,
                        reference_session_id=sess.id,
                        reference_request_id=None,
                        description=(
                            f"Hold for confirmed session: {sess.title or 'Learning Session'}"
                        ),
                        idempotency_key=f"hold:sess:{sess.id}",
                        actor_id=actor.id,
                    )

            await self._ensure_session_conversation(sess)
            counterpart_id = sess.mentor_id if actor.id == sess.learner_id else sess.learner_id
            await self.repo.add_audit(
                entity_type="skill_session",
                entity_id=sess.id,
                actor_id=actor.id,
                action="availability_confirmed",
                from_status=prev_status,
                to_status=sess.status,
            )
            sess_label = sess.title or "Learning Session"
            await self.repo.add_notification(
                user_id=counterpart_id,
                event_type="session_updated",
                title="Session availability confirmed",
                body=f"{actor.full_name} confirmed availability for \"{sess_label}\".",
                entity_type="skill_session",
                entity_id=sess.id,
            )
            await self.session.commit()
        await self.session.refresh(sess)
        return (await self._build_public_list([sess]))[0]

    async def reschedule_session(
        self, actor: Profile | User, session_id: uuid.UUID, payload: SessionReschedule
    ) -> LearningSessionPublic:
        _require_active(actor)
        sess = await self._get_session_or_404(session_id)
        if actor.id not in (sess.mentor_id, sess.learner_id):
            raise ForbiddenError("Only participants can reschedule this session.")
        if sess.status in ("completed", "cancelled", "disputed"):
            raise BadRequestError(f"Cannot reschedule a {sess.status} session.")

        start_utc = ensure_utc(payload.scheduled_start)
        if start_utc <= datetime.now(UTC):
            raise BadRequestError("Rescheduled time must be in the future.")
        end_utc = start_utc + timedelta(minutes=payload.duration_minutes)

        await self._assert_no_overlap(
            mentor_id=sess.mentor_id,
            learner_id=sess.learner_id,
            start_utc=start_utc,
            end_utc=end_utc,
            exclude_session_id=sess.id,
        )

        prev = sess.status
        sess.scheduled_start = start_utc
        sess.scheduled_end = end_utc
        sess.duration_minutes = payload.duration_minutes
        if payload.session_format is not None:
            sess.session_format = payload.session_format
        if payload.meeting_link is not None:
            sess.meeting_link = payload.meeting_link
        if payload.location is not None:
            sess.location = payload.location.strip() or None
        if payload.agenda is not None:
            sess.agenda = payload.agenda.strip()

        sess.status = "scheduled"
        sess.learner_availability_confirmed = actor.id == sess.learner_id
        sess.mentor_availability_confirmed = actor.id == sess.mentor_id

        counterpart_id = sess.mentor_id if actor.id == sess.learner_id else sess.learner_id
        await self.repo.add_audit(
            entity_type="skill_session",
            entity_id=sess.id,
            actor_id=actor.id,
            action="rescheduled",
            from_status=prev,
            to_status="scheduled",
            metadata={"scheduled_start": start_utc.isoformat()},
        )
        await self.repo.add_notification(
            user_id=counterpart_id,
            event_type="session_updated",
            title="Session rescheduled",
            body=(
                f"{actor.full_name} rescheduled \"{sess.title or 'Learning Session'}\" to "
                f"{start_utc.strftime('%d %b %Y %H:%M UTC')}."
            ),
            entity_type="skill_session",
            entity_id=sess.id,
        )
        await self.session.commit()
        await self.session.refresh(sess)
        return (await self._build_public_list([sess]))[0]

    async def cancel_session(
        self, actor: Profile | User, session_id: uuid.UUID, payload: SessionReasonPayload
    ) -> LearningSessionPublic:
        _require_active(actor)
        sess = await self._get_session_or_404(session_id)
        if actor.id not in (sess.mentor_id, sess.learner_id):
            raise ForbiddenError("Only participants can cancel this session.")
        if sess.status in ("completed", "cancelled"):
            raise BadRequestError(f"Cannot cancel a {sess.status} session.")

        prev = sess.status
        sess.status = "cancelled"
        sess.cancellation_reason = payload.reason.strip() if payload.reason else None

        if sess.learning_request_id:
            lr = await self.session.get(LearningRequest, sess.learning_request_id)
            if lr is not None and lr.status in ("pending", "accepted", "scheduled"):
                lr.status = "cancelled"

        from app.services.wallet_service import WalletService

        await WalletService(self.session).release_hold(
            learner_id=sess.learner_id,
            reference_session_id=sess.id,
            reference_request_id=sess.learning_request_id,
            description=f"Hold released on cancellation: {sess.title or 'Learning Session'}",
            idempotency_key=f"release:sess:{sess.id}",
            actor_id=actor.id,
        )

        counterpart_id = sess.mentor_id if actor.id == sess.learner_id else sess.learner_id
        await self.repo.add_audit(
            entity_type="skill_session",
            entity_id=sess.id,
            actor_id=actor.id,
            action="cancelled",
            from_status=prev,
            to_status="cancelled",
            metadata={"reason": sess.cancellation_reason},
        )
        await self.repo.add_notification(
            user_id=counterpart_id,
            event_type="session_updated",
            title="Session cancelled",
            body=f"{actor.full_name} cancelled \"{sess.title or 'Learning Session'}\".",
            entity_type="skill_session",
            entity_id=sess.id,
        )
        await self.session.commit()
        await self.session.refresh(sess)
        return (await self._build_public_list([sess]))[0]

    async def confirm_completion(
        self, actor: Profile | User, session_id: uuid.UUID
    ) -> LearningSessionPublic:
        _require_active(actor)
        sess = await self._get_session_or_404(session_id)
        if actor.id not in (sess.mentor_id, sess.learner_id):
            raise ForbiddenError("Only participants can confirm session completion.")
        if sess.status not in ("confirmed", "scheduled"):
            raise BadRequestError(
                f"Session must be confirmed or scheduled to complete (current: {sess.status})."
            )

        if actor.id == sess.learner_id:
            if sess.learner_completed:
                raise BadRequestError("You already confirmed completion.")
            sess.learner_completed = True
        else:
            if sess.mentor_completed:
                raise BadRequestError("You already confirmed completion.")
            sess.mentor_completed = True

        sess_label = sess.title or "Learning Session"
        counterpart_id = sess.mentor_id if actor.id == sess.learner_id else sess.learner_id
        if not (sess.learner_completed and sess.mentor_completed):
            await self.repo.add_audit(
                entity_type="skill_session",
                entity_id=sess.id,
                actor_id=actor.id,
                action="completion_confirmed_partial",
                from_status=sess.status,
                to_status=sess.status,
            )
            await self.repo.add_notification(
                user_id=counterpart_id,
                event_type="session_confirmation_required",
                title="Session requires your confirmation",
                body=f"{actor.full_name} confirmed completion for \"{sess_label}\".",
                entity_type="skill_session",
                entity_id=sess.id,
            )
        else:
            from app.services.wallet_service import WalletService

            wallet_svc = WalletService(self.session)
            policy = await wallet_svc.get_or_init_policy()
            hold_placed = await wallet_svc._find_hold(
                reference_session_id=sess.id,
                reference_request_id=sess.learning_request_id,
            )
            if hold_placed is None and sess.credit_cost > 0:
                await wallet_svc.place_hold(
                    learner_id=sess.learner_id,
                    amount=sess.credit_cost,
                    reference_session_id=sess.id,
                    reference_request_id=sess.learning_request_id,
                    description=f"Hold for session: {sess_label}",
                    idempotency_key=f"hold:sess:{sess.id}",
                    actor_id=actor.id,
                )

            settle_key = (
                f"settle:lr:{sess.learning_request_id}"
                if sess.learning_request_id
                else f"settle:sess:{sess.id}"
            )
            await wallet_svc.settle_hold(
                learner_id=sess.learner_id,
                mentor_id=sess.mentor_id,
                earn_amount=policy.teach_credits_per_session,
                reference_session_id=sess.id,
                reference_request_id=sess.learning_request_id,
                description=sess_label,
                idempotency_key=settle_key,
                actor_id=actor.id,
            )

            prev = sess.status
            sess.status = "completed"
            sess.completed_at = datetime.now(UTC)

            if sess.learning_request_id:
                lr = await self.session.get(LearningRequest, sess.learning_request_id)
                if lr is not None and lr.status != "completed":
                    lr.status = "completed"
                    lr.learner_confirmed_completion = True
                    lr.mentor_confirmed_completion = True

            await self.repo.add_audit(
                entity_type="skill_session",
                entity_id=sess.id,
                actor_id=actor.id,
                action="completed",
                from_status=prev,
                to_status="completed",
                metadata={"credit_cost": sess.credit_cost},
            )

            from app.services.reputation_service import ReputationService

            rep_svc = ReputationService(self.session)
            await rep_svc.evaluate_and_award_badges(sess.mentor_id)
            await rep_svc.evaluate_and_award_badges(sess.learner_id)

        await self.session.commit()
        await self.session.refresh(sess)
        return (await self._build_public_list([sess]))[0]

    async def dispute_session(
        self, actor: Profile | User, session_id: uuid.UUID, payload: SessionDisputePayload
    ) -> LearningSessionPublic:
        _require_active(actor)
        sess = await self._get_session_or_404(session_id)
        if actor.id not in (sess.mentor_id, sess.learner_id):
            raise ForbiddenError("Only participants can dispute this session.")
        if sess.status not in ("confirmed", "scheduled", "completed"):
            raise BadRequestError(f"Cannot dispute a session in status '{sess.status}'.")

        prev = sess.status
        sess.status = "disputed"
        sess.dispute_reason = payload.reason.strip()
        counterpart_id = sess.mentor_id if actor.id == sess.learner_id else sess.learner_id

        from app.services.wallet_service import WalletService

        await WalletService(self.session).freeze_for_dispute(
            learner_id=sess.learner_id,
            against_user_id=counterpart_id,
            opened_by=actor.id,
            reference_session_id=sess.id,
            reference_request_id=sess.learning_request_id,
            reason=sess.dispute_reason,
        )
        await self.repo.add_audit(
            entity_type="skill_session",
            entity_id=sess.id,
            actor_id=actor.id,
            action="disputed",
            from_status=prev,
            to_status="disputed",
            metadata={"reason": sess.dispute_reason},
        )
        sess_label = sess.title or "Learning Session"
        await self.repo.add_notification(
            user_id=counterpart_id,
            event_type="session_updated",
            title="Session flagged for dispute",
            body=f"{actor.full_name} submitted a dispute for \"{sess_label}\".",
            entity_type="skill_session",
            entity_id=sess.id,
        )
        await self.session.commit()
        await self.session.refresh(sess)
        return (await self._build_public_list([sess]))[0]

    async def submit_review(
        self, actor: Profile | User, session_id: uuid.UUID, payload: SessionReviewCreate
    ) -> SessionReviewPublic:
        from app.services.reputation_service import ReputationService

        return await ReputationService(self.session).submit_review(actor, session_id, payload)
