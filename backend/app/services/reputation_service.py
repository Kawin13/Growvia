"""Phase 8 service for verified reviews, anti-farming reputation, badges & portfolio."""
import math
import uuid
from datetime import UTC, datetime

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.models.profile import Profile
from app.models.reputation import BadgeDefinition, PortfolioItem, UserBadge
from app.models.safety import SessionReview, SkillSession, UserBlock
from app.models.skill import Skill
from app.models.user import User
from app.repositories.request_repository import RequestRepository
from app.repositories.skill_repository import SkillRepository
from app.schemas.reputation import (
    BadgeDefinitionPublic,
    PortfolioItemCreate,
    PortfolioItemPublic,
    PortfolioItemUpdate,
    PublicPortfolioBundle,
    ReputationSummaryPublic,
    SessionReviewDetailedPublic,
    UserBadgePublic,
    VerifiedContributionPublic,
)
from app.schemas.requests import PeerSummary
from app.schemas.sessions_messaging import SessionReviewCreate, SessionReviewPublic
from app.schemas.skill import UserSkillPublic

BADGE_SEEDS: tuple[dict[str, str], ...] = (
    {
        "slug": "first-contributor",
        "name": "First Contributor",
        "description": "Completed your first verified peer teaching session on Growvia.",
        "criteria_summary": "Complete at least 1 verified teaching session as mentor.",
        "tier": "bronze",
    },
    {
        "slug": "helpful-peer",
        "name": "Helpful Peer",
        "description": "Consistently earned strong peer ratings across verified sessions.",
        "criteria_summary": "Receive at least 3 peer reviews with an overall average >= 4.2/5.",
        "tier": "silver",
    },
    {
        "slug": "consistent-learner",
        "name": "Consistent Learner",
        "description": "Showed steady commitment to learning from campus peers.",
        "criteria_summary": "Complete at least 3 verified learning sessions.",
        "tier": "silver",
    },
    {
        "slug": "project-collaborator",
        "name": "Project Collaborator",
        "description": "Showcased public portfolio work alongside verified session participation.",
        "criteria_summary": "Publish 2+ public portfolio items and complete 1+ verified session.",
        "tier": "standard",
    },
    {
        "slug": "knowledge-sharer",
        "name": "Knowledge Sharer",
        "description": "Delivered repeated high-quality peer teaching sessions.",
        "criteria_summary": (
            "Complete 5+ teaching sessions, 3+ reviews, and teaching quality avg >= 4.0/5."
        ),
        "tier": "gold",
    },
)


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


class ReputationService:
    """Backend service for multi-dimensional reviews, reputation, badges, and portfolios."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = RequestRepository(session)
        self.skills_repo = SkillRepository(session)

    def _account_model(self) -> type[Profile] | type[User]:
        return Profile if get_settings().SUPABASE_URL else User

    async def _get_account(self, user_id: uuid.UUID) -> Profile | User | None:
        return await self.session.get(self._account_model(), user_id)

    async def _get_account_by_username(self, username: str) -> Profile | User | None:
        model = self._account_model()
        stmt = select(model).where(func.lower(model.username) == username.strip().lower())
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def ensure_badge_definitions(self) -> dict[str, BadgeDefinition]:
        """Idempotently seed canonical Growvia badges in PostgreSQL."""
        rows = list((await self.session.execute(select(BadgeDefinition))).scalars().all())
        by_slug = {row.slug: row for row in rows}
        inserted = False
        for seed in BADGE_SEEDS:
            if seed["slug"] not in by_slug:
                row = BadgeDefinition(**seed)
                self.session.add(row)
                by_slug[seed["slug"]] = row
                inserted = True
        if inserted:
            await self.session.flush()
        return by_slug

    async def list_badge_definitions(self) -> list[BadgeDefinitionPublic]:
        by_slug = await self.ensure_badge_definitions()
        await self.session.commit()
        order = {seed["slug"]: idx for idx, seed in enumerate(BADGE_SEEDS)}
        ordered = sorted(by_slug.values(), key=lambda b: order.get(b.slug, 99))
        return [BadgeDefinitionPublic.model_validate(item) for item in ordered]

    async def submit_review(
        self, actor: Profile | User, session_id: uuid.UUID, payload: SessionReviewCreate
    ) -> SessionReviewPublic:
        """Persist a multi-dimensional review with strict eligibility & anti-duplication."""
        _require_active(actor)
        sess = await self.session.get(SkillSession, session_id)
        if sess is None:
            raise NotFoundError("Learning session not found.")
        if actor.id not in (sess.mentor_id, sess.learner_id):
            raise ForbiddenError("Only session participants can leave a review.")
        if sess.status != "completed":
            raise BadRequestError("Reviews can only be submitted after session completion.")

        existing = (
            await self.session.execute(
                select(SessionReview).where(
                    SessionReview.session_id == sess.id,
                    SessionReview.reviewer_id == actor.id,
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            raise ConflictError("You have already reviewed this session.")

        reviewee_id = sess.mentor_id if actor.id == sess.learner_id else sess.learner_id
        reviewee = await self._get_account(reviewee_id)
        if reviewee is None:
            raise NotFoundError("Reviewed student account not found.")

        review = SessionReview(
            session_id=sess.id,
            reviewer_id=actor.id,
            reviewee_id=reviewee_id,
            rating=payload.rating,
            teaching_quality=(
                payload.teaching_quality if payload.teaching_quality is not None else payload.rating
            ),
            communication=(
                payload.communication if payload.communication is not None else payload.rating
            ),
            reliability=(
                payload.reliability if payload.reliability is not None else payload.rating
            ),
            comment=(
                payload.comment.strip()
                if payload.comment and payload.comment.strip()
                else None
            ),
        )
        self.session.add(review)
        await self.session.flush()

        await self.repo.add_notification(
            user_id=reviewee_id,
            event_type="review_received",
            title="New session review received",
            body=f"{actor.full_name} rated your session {payload.rating}/5.",
            entity_type="skill_session",
            entity_id=sess.id,
        )
        await self.evaluate_and_award_badges(reviewee_id)
        await self.session.commit()
        await self.session.refresh(review)
        return SessionReviewPublic.model_validate(review)

    async def _raw_metrics(self, user_id: uuid.UUID) -> dict:
        account = await self._get_account(user_id)
        sess_stmt = select(SkillSession).where(
            or_(SkillSession.mentor_id == user_id, SkillSession.learner_id == user_id)
        )
        sessions = list((await self.session.execute(sess_stmt)).scalars().all())

        teaching_count = sum(
            1 for s in sessions if s.status == "completed" and s.mentor_id == user_id
        )
        learning_count = sum(
            1 for s in sessions if s.status == "completed" and s.learner_id == user_id
        )
        completed_count = sum(1 for s in sessions if s.status == "completed")
        cancelled_or_disputed = sum(
            1 for s in sessions if s.status in ("cancelled", "disputed")
        )

        denom = completed_count + cancelled_or_disputed
        reliability_rate = round(completed_count / denom, 4) if denom > 0 else None

        rev_stmt = select(SessionReview).where(SessionReview.reviewee_id == user_id)
        reviews = list((await self.session.execute(rev_stmt)).scalars().all())
        reviews_count = len(reviews)

        if reviews_count > 0:
            avg_overall = round(sum(r.rating for r in reviews) / reviews_count, 2)
            avg_teaching = round(sum(r.teaching_quality for r in reviews) / reviews_count, 2)
            avg_comm = round(sum(r.communication for r in reviews) / reviews_count, 2)
            avg_rel = round(sum(r.reliability for r in reviews) / reviews_count, 2)
        else:
            avg_overall = None
            avg_teaching = None
            avg_comm = None
            avg_rel = None

        earned_badges = list(
            (
                await self.session.execute(
                    select(UserBadge)
                    .where(UserBadge.user_id == user_id)
                    .order_by(UserBadge.awarded_at.asc())
                )
            )
            .scalars()
            .all()
        )
        verified_portfolio_count = int(
            (
                await self.session.execute(
                    select(func.count(PortfolioItem.id)).where(
                        PortfolioItem.user_id == user_id,
                        PortfolioItem.verification_status != "self_reported",
                    )
                )
            ).scalar_one()
        )

        verified_achievements_count = len(earned_badges) + verified_portfolio_count
        if account is not None:
            if account.email_verified:
                verified_achievements_count += 1
            if account.college_verified:
                verified_achievements_count += 1

        # Anti-farming quality-weighted reputation score (0..100):
        # 1) Unreviewed sessions earn 0 quality points (max 45 pts, confidence ramp over 3 reviews).
        if reviews_count > 0 and avg_overall is not None:
            composite_rating = (
                (avg_overall or 0.0)
                + (avg_teaching or 0.0)
                + (avg_comm or 0.0)
                + (avg_rel or 0.0)
            ) / 4.0
            quality_norm = max(0.0, min(1.0, (composite_rating - 1.0) / 4.0))
            confidence = min(1.0, reviews_count / 3.0)
            quality_pts = 45.0 * quality_norm * confidence
        else:
            quality_pts = 0.0

        # 2) Diminishing-returns contribution points (max 25 pts):
        #    raw session volume cannot farm high score.
        teaching_pts = 20.0 * (1.0 - math.exp(-teaching_count / 4.0))
        learning_pts = 5.0 * (1.0 - math.exp(-learning_count / 4.0))

        # 3) Reliability points (max 20 pts), requiring at least 1 completed session.
        reliability_pts = (
            20.0 * reliability_rate
            if reliability_rate is not None and completed_count >= 1
            else 0.0
        )

        # 4) Verified achievements & earned badges (max 10 pts); self-reported items count 0.
        verified_pts = min(10.0, verified_achievements_count * 2.0)

        reputation_score = round(
            min(100.0, quality_pts + teaching_pts + learning_pts + reliability_pts + verified_pts),
            2,
        )

        return {
            "completed_sessions_count": completed_count,
            "teaching_contributions_count": teaching_count,
            "learning_sessions_count": learning_count,
            "cancelled_or_disputed_count": cancelled_or_disputed,
            "reliability_rate": reliability_rate,
            "reviews_count": reviews_count,
            "average_overall_rating": avg_overall,
            "average_teaching_quality": avg_teaching,
            "average_communication": avg_comm,
            "average_reliability": avg_rel,
            "verified_achievements_count": verified_achievements_count,
            "earned_badges": earned_badges,
            "reputation_score": reputation_score,
        }

    async def evaluate_and_award_badges(self, user_id: uuid.UUID) -> list[UserBadgePublic]:
        """Evaluate backend rules and award newly earned badges with DB evidence."""
        definitions = await self.ensure_badge_definitions()
        metrics = await self._raw_metrics(user_id)
        earned_slugs = {ub.badge.slug for ub in metrics["earned_badges"] if ub.badge is not None}

        public_portfolio_count = int(
            (
                await self.session.execute(
                    select(func.count(PortfolioItem.id)).where(
                        PortfolioItem.user_id == user_id,
                        PortfolioItem.is_public.is_(True),
                    )
                )
            ).scalar_one()
        )

        rules: list[tuple[str, bool, dict]] = [
            (
                "first-contributor",
                metrics["teaching_contributions_count"] >= 1,
                {"teaching_contributions_count": metrics["teaching_contributions_count"]},
            ),
            (
                "helpful-peer",
                metrics["reviews_count"] >= 3
                and (metrics["average_overall_rating"] or 0.0) >= 4.2,
                {
                    "reviews_count": metrics["reviews_count"],
                    "average_overall_rating": metrics["average_overall_rating"],
                },
            ),
            (
                "consistent-learner",
                metrics["learning_sessions_count"] >= 3,
                {"learning_sessions_count": metrics["learning_sessions_count"]},
            ),
            (
                "project-collaborator",
                public_portfolio_count >= 2 and metrics["completed_sessions_count"] >= 1,
                {
                    "public_portfolio_items": public_portfolio_count,
                    "completed_sessions_count": metrics["completed_sessions_count"],
                },
            ),
            (
                "knowledge-sharer",
                metrics["teaching_contributions_count"] >= 5
                and metrics["reviews_count"] >= 3
                and (metrics["average_teaching_quality"] or 0.0) >= 4.0,
                {
                    "teaching_contributions_count": metrics["teaching_contributions_count"],
                    "reviews_count": metrics["reviews_count"],
                    "average_teaching_quality": metrics["average_teaching_quality"],
                },
            ),
        ]

        newly_awarded: list[UserBadge] = []
        for slug, eligible, evidence in rules:
            if not eligible or slug in earned_slugs:
                continue
            badge_def = definitions.get(slug)
            if badge_def is None:
                continue
            award = UserBadge(
                user_id=user_id,
                badge_id=badge_def.id,
                evidence={**evidence, "evaluated_at": datetime.now(UTC).isoformat()},
            )
            award.badge = badge_def
            self.session.add(award)
            await self.session.flush()
            await self.repo.add_notification(
                user_id=user_id,
                event_type="badge_earned",
                title=f"Earned badge: {badge_def.name}",
                body=badge_def.description,
                entity_type="badge",
                entity_id=award.id,
            )
            newly_awarded.append(award)

        return [UserBadgePublic.model_validate(item) for item in newly_awarded]

    async def compute_reputation(self, user_id: uuid.UUID) -> ReputationSummaryPublic:
        metrics = await self._raw_metrics(user_id)
        badges = [UserBadgePublic.model_validate(ub) for ub in metrics["earned_badges"]]
        return ReputationSummaryPublic(
            user_id=user_id,
            reputation_score=metrics["reputation_score"],
            completed_sessions_count=metrics["completed_sessions_count"],
            teaching_contributions_count=metrics["teaching_contributions_count"],
            learning_sessions_count=metrics["learning_sessions_count"],
            cancelled_or_disputed_count=metrics["cancelled_or_disputed_count"],
            reliability_rate=metrics["reliability_rate"],
            reviews_count=metrics["reviews_count"],
            average_overall_rating=metrics["average_overall_rating"],
            average_teaching_quality=metrics["average_teaching_quality"],
            average_communication=metrics["average_communication"],
            average_reliability=metrics["average_reliability"],
            verified_achievements_count=metrics["verified_achievements_count"],
            earned_badges_count=len(badges),
            badges=badges,
        )

    async def list_my_items(self, actor: Profile | User) -> list[PortfolioItemPublic]:
        stmt = (
            select(PortfolioItem)
            .where(PortfolioItem.user_id == actor.id)
            .order_by(
                PortfolioItem.achieved_at.desc().nulls_last(),
                PortfolioItem.created_at.desc(),
            )
        )
        rows = list((await self.session.execute(stmt)).scalars().all())
        return [PortfolioItemPublic.model_validate(item) for item in rows]

    async def create_item(
        self, actor: Profile | User, payload: PortfolioItemCreate
    ) -> PortfolioItemPublic:
        _require_active(actor)
        if payload.skill_id is not None:
            skill = await self.session.get(Skill, payload.skill_id)
            if skill is None:
                raise NotFoundError("Referenced skill was not found.")

        item = PortfolioItem(
            user_id=actor.id,
            item_type=payload.item_type,
            title=" ".join(payload.title.split()),
            description=payload.description.strip(),
            organization_or_issuer=(
                payload.organization_or_issuer.strip()
                if payload.organization_or_issuer and payload.organization_or_issuer.strip()
                else None
            ),
            external_url=payload.external_url,
            skill_id=payload.skill_id,
            achieved_at=payload.achieved_at,
            is_public=payload.is_public,
            # Integrity guard: user-submitted portfolio entries remain explicitly self-reported.
            verification_status="self_reported",
        )
        self.session.add(item)
        await self.session.flush()
        await self.evaluate_and_award_badges(actor.id)
        await self.session.commit()
        await self.session.refresh(item)
        return PortfolioItemPublic.model_validate(item)

    async def update_item(
        self, actor: Profile | User, item_id: uuid.UUID, payload: PortfolioItemUpdate
    ) -> PortfolioItemPublic:
        _require_active(actor)
        item = await self.session.get(PortfolioItem, item_id)
        if item is None:
            raise NotFoundError("Portfolio item not found.")
        if item.user_id != actor.id:
            raise ForbiddenError("Only the portfolio owner can modify this item.")

        if payload.item_type is not None:
            item.item_type = payload.item_type
        if payload.title is not None:
            item.title = " ".join(payload.title.split())
        if payload.description is not None:
            item.description = payload.description.strip()
        if "organization_or_issuer" in payload.model_fields_set:
            item.organization_or_issuer = (
                payload.organization_or_issuer.strip()
                if payload.organization_or_issuer and payload.organization_or_issuer.strip()
                else None
            )
        if "external_url" in payload.model_fields_set:
            item.external_url = payload.external_url
        if "skill_id" in payload.model_fields_set:
            if payload.skill_id is not None:
                found_skill = await self.session.get(Skill, payload.skill_id)
                if found_skill is None:
                    raise NotFoundError("Referenced skill was not found.")
            item.skill_id = payload.skill_id
        if "achieved_at" in payload.model_fields_set:
            item.achieved_at = payload.achieved_at
        if payload.is_public is not None:
            item.is_public = payload.is_public

        await self.evaluate_and_award_badges(actor.id)
        await self.session.commit()
        await self.session.refresh(item)
        return PortfolioItemPublic.model_validate(item)

    async def delete_item(self, actor: Profile | User, item_id: uuid.UUID) -> None:
        _require_active(actor)
        item = await self.session.get(PortfolioItem, item_id)
        if item is None:
            raise NotFoundError("Portfolio item not found.")
        if item.user_id != actor.id:
            raise ForbiddenError("Only the portfolio owner can delete this item.")
        await self.session.delete(item)
        await self.session.commit()

    async def get_public_portfolio_bundle(
        self, username: str, viewer: Profile | User | None = None
    ) -> PublicPortfolioBundle:
        target = await self._get_account_by_username(username)
        if target is None or not target.is_active or target.is_suspended:
            raise NotFoundError("Student portfolio not found.")

        is_owner = viewer is not None and viewer.id == target.id

        if viewer is not None and not is_owner:
            block_stmt = select(UserBlock).where(
                or_(
                    (UserBlock.blocker_id == viewer.id) & (UserBlock.blocked_id == target.id),
                    (UserBlock.blocker_id == target.id) & (UserBlock.blocked_id == viewer.id),
                )
            )
            if (await self.session.execute(block_stmt)).scalar_one_or_none() is not None:
                raise ForbiddenError("This student portfolio is unavailable.")

        if not is_owner:
            if target.profile_visibility == "private":
                raise ForbiddenError("This student portfolio is private.")
            if target.profile_visibility == "campus_only":
                if viewer is None:
                    raise ForbiddenError(
                        "Sign in with a verified campus profile to view this portfolio."
                    )
                same_college_id = (
                    viewer.college_id is not None
                    and target.college_id is not None
                    and viewer.college_id == target.college_id
                )
                same_college_name = (
                    bool(viewer.college_name)
                    and bool(target.college_name)
                    and viewer.college_name.strip().lower() == target.college_name.strip().lower()
                )
                if not (same_college_id or same_college_name):
                    raise ForbiddenError(
                        "This portfolio is visible only to students from the same college."
                    )

        user_skills = await self.skills_repo.list_user_skills(target.id)
        offered = [UserSkillPublic.model_validate(s) for s in user_skills if s.direction == "teach"]
        wanted = [UserSkillPublic.model_validate(s) for s in user_skills if s.direction == "learn"]

        reputation = await self.compute_reputation(target.id)

        contrib_stmt = (
            select(SkillSession)
            .where(
                SkillSession.mentor_id == target.id,
                SkillSession.status == "completed",
            )
            .order_by(SkillSession.completed_at.desc().nulls_last(), SkillSession.created_at.desc())
            .limit(25)
        )
        taught_sessions = list((await self.session.execute(contrib_stmt)).scalars().all())
        learner_ids = [s.learner_id for s in taught_sessions]
        learners = await self.repo.get_peers_map(self._account_model(), learner_ids)
        contributions = [
            VerifiedContributionPublic(
                session_id=s.id,
                title=s.title or "Peer Teaching Session",
                skill_name=s.skill.name if s.skill is not None else None,
                duration_minutes=s.duration_minutes,
                completed_at=s.completed_at or s.updated_at,
                learner_name=learners[s.learner_id].full_name if s.learner_id in learners else None,
            )
            for s in taught_sessions
        ]

        rev_stmt = (
            select(SessionReview)
            .where(SessionReview.reviewee_id == target.id)
            .order_by(SessionReview.created_at.desc())
            .limit(30)
        )
        review_rows = list((await self.session.execute(rev_stmt)).scalars().all())
        reviewer_map = await self.repo.get_peers_map(
            self._account_model(), [r.reviewer_id for r in review_rows]
        )
        reviews = [
            SessionReviewDetailedPublic(
                id=r.id,
                session_id=r.session_id,
                reviewer=_to_peer(reviewer_map.get(r.reviewer_id)),
                rating=r.rating,
                teaching_quality=r.teaching_quality,
                communication=r.communication,
                reliability=r.reliability,
                comment=r.comment,
                created_at=r.created_at,
            )
            for r in review_rows
        ]

        item_stmt = select(PortfolioItem).where(PortfolioItem.user_id == target.id)
        if not is_owner:
            item_stmt = item_stmt.where(PortfolioItem.is_public.is_(True))
        item_stmt = item_stmt.order_by(
            PortfolioItem.achieved_at.desc().nulls_last(), PortfolioItem.created_at.desc()
        )
        items = [
            PortfolioItemPublic.model_validate(item)
            for item in (await self.session.execute(item_stmt)).scalars().all()
        ]

        return PublicPortfolioBundle(
            user_id=target.id,
            username=target.username,
            full_name=target.full_name,
            avatar_url=target.avatar_url,
            college_name=target.college_name,
            college_verified=target.college_verified,
            degree=target.degree,
            branch=target.branch,
            graduation_year=target.graduation_year,
            city=target.city,
            state=target.state,
            bio=target.bio,
            profile_visibility=target.profile_visibility,
            share_path=f"/portfolio/{target.username}",
            skills_offered=offered,
            skills_wanted=wanted,
            reputation=reputation,
            verified_contributions=contributions,
            reviews=reviews,
            items=items,
        )

    @staticmethod
    def export_portfolio_markdown(bundle: PublicPortfolioBundle) -> str:
        lines: list[str] = [
            f"# {bundle.full_name} (@{bundle.username}) — Growvia Student Portfolio",
            "",
            f"- **College:** {bundle.college_name or 'Not specified'} "
            f"({'Verified Campus Member' if bundle.college_verified else 'Self-declared'})",
        ]
        if bundle.degree or bundle.branch:
            academic_parts = " / ".join(
                part for part in (bundle.degree, bundle.branch) if part
            )
            grad_suffix = f" (Class of {bundle.graduation_year})" if bundle.graduation_year else ""
            lines.append(f"- **Academic:** {academic_parts}{grad_suffix}")
        if bundle.city or bundle.state:
            lines.append(
                f"- **Location:** {', '.join(part for part in (bundle.city, bundle.state) if part)}"
            )
        if bundle.bio:
            lines.extend(["", bundle.bio])

        rep = bundle.reputation
        lines.extend(
            [
                "",
                "## Verified Reputation & Activity",
                f"- **Reputation Score:** {rep.reputation_score} / 100",
                f"- **Completed Sessions:** {rep.completed_sessions_count} "
                f"({rep.teaching_contributions_count} taught, "
                f"{rep.learning_sessions_count} learned)",
                f"- **Peer Reviews Received:** {rep.reviews_count}"
                + (
                    f" (Overall {rep.average_overall_rating}/5, "
                    f"Teaching {rep.average_teaching_quality}/5, "
                    f"Communication {rep.average_communication}/5, "
                    f"Reliability {rep.average_reliability}/5)"
                    if rep.average_overall_rating is not None
                    else " (No peer reviews yet)"
                ),
            ]
        )

        if rep.badges:
            lines.extend(["", "## Earned Growvia Badges"])
            for ub in rep.badges:
                lines.append(f"- **{ub.badge.name}** ({ub.badge.tier}): {ub.badge.description}")

        if bundle.skills_offered:
            lines.extend(["", "## Skills Offered (Self-declared unless verified by sessions)"])
            for us in bundle.skills_offered:
                skill_label = us.skill.name if us.skill else "Skill"
                lines.append(f"- {skill_label} ({us.proficiency}) — Self-declared")

        if bundle.verified_contributions:
            lines.extend(["", "## Verified Teaching Contributions"])
            for c in bundle.verified_contributions:
                skill_note = f" [{c.skill_name}]" if c.skill_name else ""
                lines.append(f"- {c.title}{skill_note} ({c.duration_minutes} mins)")

        if bundle.items:
            lines.extend(["", "## Portfolio Entries (Self-reported unless marked Verified)"])
            for item in bundle.items:
                label = item.item_type.replace("_", " ").title()
                issuer = f" — {item.organization_or_issuer}" if item.organization_or_issuer else ""
                status_tag = (
                    "Verified"
                    if item.verification_status != "self_reported"
                    else "Self-reported (not professionally certified)"
                )
                lines.append(f"- **[{label}] {item.title}**{issuer} ({status_tag})")
                lines.append(f"  {item.description}")

        return "\n".join(lines) + "\n"
