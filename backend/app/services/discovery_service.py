"""Transparent rule-based peer discovery, matching & user blocking service."""
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import BadRequestError, NotFoundError
from app.models.profile import Profile
from app.models.skill import UserSkill
from app.models.user import User
from app.repositories.discovery_repository import DiscoveryRepository
from app.repositories.skill_repository import SkillRepository
from app.schemas.common import PaginatedResponse
from app.schemas.discovery import BlockedUserInfo, DiscoverStudentCard
from app.schemas.skill import UserSkillPublic
from app.utils.pagination import compute_total_pages

PROFICIENCY_RANK = {"beginner": 1, "intermediate": 2, "advanced": 3}


def _ensure_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


class DiscoveryService:
    """Computes explainable rule-based peer matches and paginated discovery results."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = DiscoveryRepository(session)
        self.skills_repo = SkillRepository(session)

    def _model_cls(self) -> type[Profile] | type[User]:
        return Profile if get_settings().SUPABASE_URL else User

    async def discover_students(
        self,
        *,
        viewer: Profile | User | None,
        mode: str = "browse",
        q: str | None = None,
        skill_id: uuid.UUID | None = None,
        skill_slug: str | None = None,
        college_id: uuid.UUID | None = None,
        state: str | None = None,
        city: str | None = None,
        proficiency: str | None = None,
        learning_format: str | None = None,
        min_availability_hours: int | None = None,
        page: int = 1,
        page_size: int = 12,
    ) -> PaginatedResponse[DiscoverStudentCard]:
        model_cls = self._model_cls()
        viewer_skills = (
            await self.skills_repo.list_user_skills(viewer.id) if viewer is not None else []
        )
        viewer_learn = {s.skill_id: s for s in viewer_skills if s.direction == "learn"}
        viewer_teach = {s.skill_id: s for s in viewer_skills if s.direction == "teach"}

        use_matching = viewer is not None and mode == "matches"
        overlap_ids = set(viewer_learn.keys()) if (use_matching and viewer_learn) else None

        candidates, total = await self.repo.search_eligible_students(
            model_cls=model_cls,
            viewer=viewer,
            q=q,
            skill_id=skill_id,
            skill_slug=skill_slug,
            college_id=college_id,
            state=state,
            city=city,
            proficiency=proficiency,
            learning_format=learning_format,
            min_availability_hours=min_availability_hours,
            require_teach_overlap_ids=overlap_ids,
            page=page,
            page_size=page_size,
            fetch_all_for_scoring=use_matching,
        )

        candidate_ids = [c.id for c in candidates]
        skills_by_user = await self.skills_repo.list_user_skills_batch(candidate_ids)
        metrics_by_user = await self.repo.get_session_and_review_metrics(candidate_ids)

        cards: list[DiscoverStudentCard] = []
        for candidate in candidates:
            c_skills = skills_by_user.get(candidate.id, [])
            c_offered = [s for s in c_skills if s.direction == "teach"]
            c_wanted = [s for s in c_skills if s.direction == "learn"]
            metrics = metrics_by_user.get(candidate.id, {})

            score: int | None = None
            reasons: list[str] = []
            if viewer is not None:
                score, reasons = self._score_match(
                    viewer=viewer,
                    viewer_learn=viewer_learn,
                    viewer_teach=viewer_teach,
                    candidate=candidate,
                    candidate_offered=c_offered,
                    candidate_wanted=c_wanted,
                    metrics=metrics,
                )

            cards.append(
                DiscoverStudentCard(
                    id=candidate.id,
                    username=candidate.username,
                    full_name=candidate.full_name,
                    avatar_url=candidate.avatar_url,
                    college_id=candidate.college_id,
                    college_name=candidate.college_name,
                    college_verified=candidate.college_verified,
                    degree=candidate.degree,
                    branch=candidate.branch,
                    graduation_year=candidate.graduation_year,
                    city=candidate.city,
                    state=candidate.state,
                    preferred_language=candidate.preferred_language,
                    preferred_learning_format=candidate.preferred_learning_format,  # type: ignore[arg-type]
                    weekly_availability_hours=candidate.weekly_availability_hours,
                    availability_notes=candidate.availability_notes,
                    skills_offered=[UserSkillPublic.model_validate(s) for s in c_offered],
                    skills_wanted=[UserSkillPublic.model_validate(s) for s in c_wanted],
                    completed_sessions_count=metrics.get("completed_sessions", 0),
                    average_rating=metrics.get("average_rating"),
                    reviews_count=metrics.get("reviews_count", 0),
                    match_score=score,
                    match_reasons=reasons,
                    last_active_at=candidate.last_active_at,
                )
            )

        if use_matching:
            cards.sort(
                key=lambda c: (
                    c.match_score or 0,
                    c.completed_sessions_count,
                    _ensure_utc(c.last_active_at),
                ),
                reverse=True,
            )
            total = len(cards)
            start = (page - 1) * page_size
            cards = cards[start : start + page_size]

        return PaginatedResponse[DiscoverStudentCard](
            items=cards,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=compute_total_pages(total, page_size),
        )

    def _score_match(
        self,
        *,
        viewer: Profile | User,
        viewer_learn: dict[uuid.UUID, UserSkill],
        viewer_teach: dict[uuid.UUID, UserSkill],
        candidate: Profile | User,
        candidate_offered: list[UserSkill],
        candidate_wanted: list[UserSkill],
        metrics: dict,
    ) -> tuple[int, list[str]]:
        """Deterministic rule-based scoring (0–100) with clear explanations."""
        score = 0
        reasons: list[str] = []

        # 1. Skill complementarity & proficiency compatibility (up to 60 pts)
        taught_matches: list[UserSkill] = [
            cs for cs in candidate_offered if cs.skill_id in viewer_learn
        ]
        if taught_matches:
            skill_pts = min(40, 30 + (len(taught_matches) - 1) * 10)
            score += skill_pts
            names = ", ".join(m.skill.name for m in taught_matches[:3])
            reasons.append(f"Teaches {names} that you want to learn")

            best_prof_pts = 0
            best_label = ""
            for match in taught_matches:
                target = viewer_learn[match.skill_id]
                cand_rank = PROFICIENCY_RANK.get(match.proficiency, 1)
                want_rank = PROFICIENCY_RANK.get(target.proficiency, 1)
                if cand_rank > want_rank:
                    pts = 15
                elif cand_rank == want_rank:
                    pts = 10
                else:
                    pts = 5
                if pts > best_prof_pts:
                    best_prof_pts = pts
                    best_label = f"{match.proficiency.capitalize()} in {match.skill.name}"
            score += best_prof_pts
            if best_label:
                reasons.append(f"Proficiency match ({best_label})")

        # Mutual swap bonus (up to 5 pts)
        mutual_swap = [cw for cw in candidate_wanted if cw.skill_id in viewer_teach]
        if mutual_swap:
            score += 5
            swap_names = ", ".join(m.skill.name for m in mutual_swap[:2])
            reasons.append(f"Mutual skill swap: wants to learn {swap_names}")

        # 2. Availability overlap (up to 15 pts)
        if candidate.weekly_availability_hours > 0 and viewer.weekly_availability_hours > 0:
            overlap = min(candidate.weekly_availability_hours, viewer.weekly_availability_hours)
            avail_pts = 15 if overlap >= 4 else 10 if overlap >= 2 else 6
            score += avail_pts
            reasons.append(
                f"{candidate.weekly_availability_hours} hrs/week availability overlaps with yours"
            )

        # 3. Language & learning format compatibility (up to 10 pts)
        if (
            candidate.preferred_language
            and viewer.preferred_language
            and candidate.preferred_language.strip().lower()
            == viewer.preferred_language.strip().lower()
        ):
            score += 6
            reasons.append(f"Shares preferred language ({candidate.preferred_language})")

        if (
            candidate.preferred_learning_format == viewer.preferred_learning_format
            or candidate.preferred_learning_format == "flexible"
            or viewer.preferred_learning_format == "flexible"
        ):
            score += 4

        # 4. Completed sessions, reliability & recent activity (up to 15 pts)
        completed = int(metrics.get("completed_sessions", 0))
        negative = int(metrics.get("negative_sessions", 0))
        avg_rating = metrics.get("average_rating")
        if completed > 0:
            session_pts = min(10, completed * 2)
            total_attempts = completed + negative
            reliability = completed / total_attempts if total_attempts > 0 else 1.0
            if reliability >= 0.85:
                session_pts += 2
            score += min(12, session_pts)
            rating_txt = f" · {avg_rating:.1f}★ rating" if avg_rating is not None else ""
            reasons.append(f"{completed} completed peer session(s){rating_txt}")

        if _ensure_utc(candidate.last_active_at) >= datetime.now(UTC) - timedelta(days=14):
            score += 3
            if not reasons:
                reasons.append("Recently active on Growvia")

        return min(100, score), reasons

    async def block_user(self, blocker_id: uuid.UUID, blocked_id: uuid.UUID) -> None:
        if blocker_id == blocked_id:
            raise BadRequestError("You cannot block yourself.")
        await self.repo.block_user(blocker_id, blocked_id)
        await self.session.commit()

    async def unblock_user(self, blocker_id: uuid.UUID, blocked_id: uuid.UUID) -> None:
        deleted = await self.repo.unblock_user(blocker_id, blocked_id)
        if deleted == 0:
            raise NotFoundError("Block record not found.")
        await self.session.commit()

    async def list_blocked_users(self, blocker_id: uuid.UUID) -> list[BlockedUserInfo]:
        rows = await self.repo.list_blocked_users(blocker_id, self._model_cls())
        return [
            BlockedUserInfo(
                blocked_id=block.blocked_id,
                username=target.username if target else None,
                full_name=target.full_name if target else None,
                created_at=block.created_at,
            )
            for block, target in rows
        ]
