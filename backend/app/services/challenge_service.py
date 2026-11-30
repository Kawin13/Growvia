"""Phase 10 service for Daily Skill Challenges, Submissions, Reviews & Notification Preferences."""
import uuid
from datetime import UTC, datetime

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.models.challenges import (
    ChallengeSubmission,
    NotificationPreference,
    SkillChallenge,
)
from app.models.profile import Profile
from app.models.user import User
from app.repositories.request_repository import RequestRepository, ensure_utc
from app.schemas.challenges import (
    ChallengeSubmissionCreate,
    ChallengeSubmissionPublic,
    ChallengeSubmissionReview,
    NotificationPreferencePublic,
    NotificationPreferenceUpdate,
    SkillChallengeAdminPublic,
    SkillChallengeCreate,
    SkillChallengePublic,
    SkillChallengeUpdate,
)
from app.schemas.requests import PeerSummary
from app.services.wallet_service import WalletService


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


class ChallengeService:
    """Manages skill challenge lifecycle, objective validation, subjective reviews & prefs."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = RequestRepository(session)

    def _model_cls(self) -> type[Profile] | type[User]:
        return Profile if get_settings().SUPABASE_URL else User

    def _to_submission_public(
        self,
        sub: ChallengeSubmission,
        *,
        challenge: SkillChallenge | None = None,
        student: PeerSummary | None = None,
    ) -> ChallengeSubmissionPublic:
        ch = challenge or sub.challenge
        return ChallengeSubmissionPublic(
            id=sub.id,
            challenge_id=sub.challenge_id,
            challenge_title=ch.title if ch else None,
            challenge_category=ch.category if ch else None,
            student_id=sub.student_id,
            student=student,
            answer_text=sub.answer_text,
            attachment_url=sub.attachment_url,
            status=sub.status,  # type: ignore[arg-type]
            score=sub.score,
            reviewer_id=sub.reviewer_id,
            reviewer_feedback=sub.reviewer_feedback,
            reviewed_at=sub.reviewed_at,
            credits_awarded=sub.credits_awarded,
            ledger_transaction_id=sub.ledger_transaction_id,
            created_at=sub.created_at,
            updated_at=sub.updated_at,
        )

    def _to_challenge_public(
        self,
        ch: SkillChallenge,
        submission: ChallengeSubmission | None = None,
    ) -> SkillChallengePublic:
        return SkillChallengePublic(
            id=ch.id,
            title=ch.title,
            category=ch.category,  # type: ignore[arg-type]
            difficulty=ch.difficulty,  # type: ignore[arg-type]
            instructions=ch.instructions,
            evaluation_type=ch.evaluation_type,  # type: ignore[arg-type]
            objective_options=ch.objective_options,
            credit_reward=ch.credit_reward,
            status=ch.status,  # type: ignore[arg-type]
            available_from=ch.available_from,
            available_until=ch.available_until,
            my_submission=self._to_submission_public(submission, challenge=ch)
            if submission is not None
            else None,
            created_at=ch.created_at,
        )

    async def create_challenge(
        self, admin_user: Profile | User, payload: SkillChallengeCreate
    ) -> SkillChallengeAdminPublic:
        ch = SkillChallenge(
            title=" ".join(payload.title.split()),
            category=payload.category,
            difficulty=payload.difficulty,
            instructions=payload.instructions.strip(),
            evaluation_type=payload.evaluation_type,
            objective_options=payload.objective_options,
            objective_answer=payload.objective_answer.strip()
            if payload.objective_answer and payload.objective_answer.strip()
            else None,
            credit_reward=payload.credit_reward,
            status=payload.status,
            available_from=payload.available_from,
            available_until=payload.available_until,
            created_by=admin_user.id,
        )
        self.session.add(ch)
        await self.session.flush()
        await self.repo.add_audit(
            entity_type="skill_challenge",
            entity_id=ch.id,
            actor_id=admin_user.id,
            action="created",
            from_status=None,
            to_status=ch.status,
            metadata={"category": ch.category, "credit_reward": ch.credit_reward},
        )
        await self.session.commit()
        await self.session.refresh(ch)
        return SkillChallengeAdminPublic(
            **self._to_challenge_public(ch).model_dump(),
            objective_answer=ch.objective_answer,
            submissions_count=0,
            pending_reviews_count=0,
        )

    async def update_challenge(
        self,
        admin_user: Profile | User,
        challenge_id: uuid.UUID,
        payload: SkillChallengeUpdate,
    ) -> SkillChallengeAdminPublic:
        ch = await self.session.get(SkillChallenge, challenge_id)
        if ch is None:
            raise NotFoundError("Skill challenge not found.")

        prev_status = ch.status
        if payload.title is not None:
            ch.title = " ".join(payload.title.split())
        if payload.category is not None:
            ch.category = payload.category
        if payload.difficulty is not None:
            ch.difficulty = payload.difficulty
        if payload.instructions is not None:
            ch.instructions = payload.instructions.strip()
        if "objective_options" in payload.model_fields_set:
            ch.objective_options = payload.objective_options
        if "objective_answer" in payload.model_fields_set:
            ch.objective_answer = (
                payload.objective_answer.strip()
                if payload.objective_answer and payload.objective_answer.strip()
                else None
            )
        if payload.credit_reward is not None:
            ch.credit_reward = payload.credit_reward
        if payload.status is not None:
            ch.status = payload.status
        if "available_from" in payload.model_fields_set:
            ch.available_from = payload.available_from
        if "available_until" in payload.model_fields_set:
            ch.available_until = payload.available_until

        await self.repo.add_audit(
            entity_type="skill_challenge",
            entity_id=ch.id,
            actor_id=admin_user.id,
            action="updated",
            from_status=prev_status,
            to_status=ch.status,
            metadata={"title": ch.title},
        )
        await self.session.commit()
        await self.session.refresh(ch)

        total_subs = int(
            (
                await self.session.execute(
                    select(func.count(ChallengeSubmission.id)).where(
                        ChallengeSubmission.challenge_id == ch.id
                    )
                )
            ).scalar_one()
        )
        pending_subs = int(
            (
                await self.session.execute(
                    select(func.count(ChallengeSubmission.id)).where(
                        ChallengeSubmission.challenge_id == ch.id,
                        ChallengeSubmission.status == "pending_review",
                    )
                )
            ).scalar_one()
        )
        return SkillChallengeAdminPublic(
            **self._to_challenge_public(ch).model_dump(),
            objective_answer=ch.objective_answer,
            submissions_count=total_subs,
            pending_reviews_count=pending_subs,
        )

    async def list_admin_challenges(self) -> list[SkillChallengeAdminPublic]:
        rows = list(
            (
                await self.session.execute(
                    select(SkillChallenge).order_by(SkillChallenge.created_at.desc())
                )
            )
            .scalars()
            .all()
        )
        counts_rows = (
            await self.session.execute(
                select(
                    ChallengeSubmission.challenge_id,
                    func.count(ChallengeSubmission.id),
                ).group_by(ChallengeSubmission.challenge_id)
            )
        ).all()
        pend_rows = (
            await self.session.execute(
                select(
                    ChallengeSubmission.challenge_id,
                    func.count(ChallengeSubmission.id),
                )
                .where(ChallengeSubmission.status == "pending_review")
                .group_by(ChallengeSubmission.challenge_id)
            )
        ).all()
        tot_map = {cid: int(cnt) for cid, cnt in counts_rows}
        pend_map = {cid: int(cnt) for cid, cnt in pend_rows}

        return [
            SkillChallengeAdminPublic(
                **self._to_challenge_public(ch).model_dump(),
                objective_answer=ch.objective_answer,
                submissions_count=tot_map.get(ch.id, 0),
                pending_reviews_count=pend_map.get(ch.id, 0),
            )
            for ch in rows
        ]

    async def list_available_challenges(
        self,
        actor: Profile | User,
        *,
        category: str | None = None,
    ) -> list[SkillChallengePublic]:
        now = datetime.now(UTC)
        stmt = select(SkillChallenge).where(
            SkillChallenge.status == "published",
            or_(SkillChallenge.available_from.is_(None), SkillChallenge.available_from <= now),
            or_(SkillChallenge.available_until.is_(None), SkillChallenge.available_until >= now),
        )
        if category and category != "all":
            stmt = stmt.where(SkillChallenge.category == category)
        rows = list(
            (await self.session.execute(stmt.order_by(SkillChallenge.created_at.desc())))
            .scalars()
            .all()
        )
        if not rows:
            return []

        subs = list(
            (
                await self.session.execute(
                    select(ChallengeSubmission).where(
                        ChallengeSubmission.student_id == actor.id,
                        ChallengeSubmission.challenge_id.in_([c.id for c in rows]),
                    )
                )
            )
            .scalars()
            .all()
        )
        sub_map = {s.challenge_id: s for s in subs}
        return [self._to_challenge_public(ch, sub_map.get(ch.id)) for ch in rows]

    async def get_challenge_detail(
        self, actor: Profile | User, challenge_id: uuid.UUID
    ) -> SkillChallengePublic:
        """Return challenge instructions for a student — NEVER awards credits on view."""
        ch = await self.session.get(SkillChallenge, challenge_id)
        if ch is None or ch.status != "published":
            raise NotFoundError("Skill challenge is not available.")
        sub = (
            await self.session.execute(
                select(ChallengeSubmission).where(
                    ChallengeSubmission.challenge_id == ch.id,
                    ChallengeSubmission.student_id == actor.id,
                )
            )
        ).scalar_one_or_none()
        return self._to_challenge_public(ch, sub)

    async def submit_challenge(
        self,
        actor: Profile | User,
        challenge_id: uuid.UUID,
        payload: ChallengeSubmissionCreate,
    ) -> ChallengeSubmissionPublic:
        _require_active(actor)
        ch = await self.session.get(SkillChallenge, challenge_id)
        if ch is None or ch.status != "published":
            raise NotFoundError("Skill challenge is not available.")

        now = datetime.now(UTC)
        if ch.available_from and ensure_utc(ch.available_from) > now:
            raise BadRequestError("This challenge is not open yet.")
        if ch.available_until and ensure_utc(ch.available_until) < now:
            raise BadRequestError("This challenge submission window has closed.")

        existing = (
            await self.session.execute(
                select(ChallengeSubmission).where(
                    ChallengeSubmission.challenge_id == ch.id,
                    ChallengeSubmission.student_id == actor.id,
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            raise ConflictError("You have already submitted an answer for this challenge.")

        sub = ChallengeSubmission(
            challenge_id=ch.id,
            student_id=actor.id,
            answer_text=payload.answer_text.strip() if payload.answer_text else None,
            attachment_url=payload.attachment_url,
            status="pending_review",
            credits_awarded=0,
        )

        if ch.evaluation_type == "objective":
            submitted_norm = " ".join((payload.answer_text or "").strip().lower().split())
            expected_norm = " ".join((ch.objective_answer or "").strip().lower().split())
            sub.reviewed_at = now
            if submitted_norm and submitted_norm == expected_norm:
                sub.status = "passed"
                sub.score = 100
                sub.reviewer_feedback = "Objective answer verified automatically."
                if ch.credit_reward > 0:
                    async with WalletService.lock_for(actor.id):
                        tx = await WalletService(self.session).issue_challenge_reward(
                            student_id=actor.id,
                            amount=ch.credit_reward,
                            challenge_id=ch.id,
                            challenge_title=ch.title,
                            actor_id=actor.id,
                        )
                        if tx is not None:
                            sub.credits_awarded = ch.credit_reward
                            sub.ledger_transaction_id = tx.id
            else:
                sub.status = "needs_revision"
                sub.score = 0
                sub.reviewer_feedback = "Answer did not match the expected objective solution."
        else:
            await self.repo.add_notification(
                user_id=actor.id,
                event_type="challenge_result",
                title="Challenge submission received",
                body=f"Your submission for \"{ch.title}\" is queued for reviewer evaluation.",
                entity_type="skill_challenge",
                entity_id=ch.id,
            )

        self.session.add(sub)
        await self.session.commit()
        await self.session.refresh(sub)
        return self._to_submission_public(sub, challenge=ch, student=_to_peer(actor))

    async def list_pending_submissions(self) -> list[ChallengeSubmissionPublic]:
        rows = list(
            (
                await self.session.execute(
                    select(ChallengeSubmission)
                    .where(ChallengeSubmission.status == "pending_review")
                    .order_by(ChallengeSubmission.created_at.asc())
                )
            )
            .scalars()
            .all()
        )
        peers = await self.repo.get_peers_map(
            self._model_cls(), [s.student_id for s in rows]
        )
        return [
            self._to_submission_public(s, student=_to_peer(peers.get(s.student_id)))
            for s in rows
        ]

    async def review_submission(
        self,
        reviewer: Profile | User,
        submission_id: uuid.UUID,
        payload: ChallengeSubmissionReview,
    ) -> ChallengeSubmissionPublic:
        sub = await self.session.get(ChallengeSubmission, submission_id)
        if sub is None:
            raise NotFoundError("Challenge submission not found.")
        if sub.status == "passed":
            raise ConflictError("This submission has already been passed and settled.")

        ch = await self.session.get(SkillChallenge, sub.challenge_id)
        if ch is None:
            raise NotFoundError("Parent challenge not found.")

        prev_status = sub.status
        sub.status = payload.status
        sub.score = payload.score
        sub.reviewer_id = reviewer.id
        sub.reviewer_feedback = payload.feedback.strip()
        sub.reviewed_at = datetime.now(UTC)

        if payload.status == "passed" and sub.credits_awarded == 0 and ch.credit_reward > 0:
            async with WalletService.lock_for(sub.student_id):
                tx = await WalletService(self.session).issue_challenge_reward(
                    student_id=sub.student_id,
                    amount=ch.credit_reward,
                    challenge_id=ch.id,
                    challenge_title=ch.title,
                    actor_id=reviewer.id,
                )
                if tx is not None:
                    sub.credits_awarded = ch.credit_reward
                    sub.ledger_transaction_id = tx.id

        await self.repo.add_notification(
            user_id=sub.student_id,
            event_type="challenge_result",
            title=f"Challenge reviewed: {ch.title}",
            body=(
                f"Status: {payload.status.replace('_', ' ')} ({payload.score}/100). "
                f"{sub.reviewer_feedback}"
            ),
            entity_type="challenge_submission",
            entity_id=sub.id,
        )
        await self.repo.add_audit(
            entity_type="challenge_submission",
            entity_id=sub.id,
            actor_id=reviewer.id,
            action="reviewed",
            from_status=prev_status,
            to_status=sub.status,
            metadata={"score": sub.score, "credits_awarded": sub.credits_awarded},
        )
        await self.session.commit()
        await self.session.refresh(sub)
        peers = await self.repo.get_peers_map(self._model_cls(), [sub.student_id])
        return self._to_submission_public(
            sub, challenge=ch, student=_to_peer(peers.get(sub.student_id))
        )

    async def get_notification_preferences(
        self, actor: Profile | User
    ) -> NotificationPreferencePublic:
        pref = await self.session.get(NotificationPreference, actor.id)
        smtp_ready = bool(get_settings().SMTP_HOST.strip())
        if pref is None:
            return NotificationPreferencePublic(
                in_app_messages=True,
                in_app_sessions=True,
                in_app_requests=True,
                in_app_challenges=True,
                in_app_credits=True,
                email_notifications_enabled=False,
                email_provider_configured=smtp_ready,
            )
        return NotificationPreferencePublic(
            in_app_messages=pref.in_app_messages,
            in_app_sessions=pref.in_app_sessions,
            in_app_requests=pref.in_app_requests,
            in_app_challenges=pref.in_app_challenges,
            in_app_credits=pref.in_app_credits,
            email_notifications_enabled=pref.email_notifications_enabled and smtp_ready,
            email_provider_configured=smtp_ready,
        )

    async def update_notification_preferences(
        self, actor: Profile | User, payload: NotificationPreferenceUpdate
    ) -> NotificationPreferencePublic:
        smtp_ready = bool(get_settings().SMTP_HOST.strip())
        if payload.email_notifications_enabled is True and not smtp_ready:
            raise BadRequestError(
                "Email delivery provider (SMTP) is not configured yet; "
                "email notifications remain disabled."
            )

        pref = await self.session.get(NotificationPreference, actor.id)
        if pref is None:
            pref = NotificationPreference(user_id=actor.id)
            self.session.add(pref)

        if payload.in_app_messages is not None:
            pref.in_app_messages = payload.in_app_messages
        if payload.in_app_sessions is not None:
            pref.in_app_sessions = payload.in_app_sessions
        if payload.in_app_requests is not None:
            pref.in_app_requests = payload.in_app_requests
        if payload.in_app_challenges is not None:
            pref.in_app_challenges = payload.in_app_challenges
        if payload.in_app_credits is not None:
            pref.in_app_credits = payload.in_app_credits
        if payload.email_notifications_enabled is not None:
            pref.email_notifications_enabled = payload.email_notifications_enabled

        await self.session.commit()
        return await self.get_notification_preferences(actor)
