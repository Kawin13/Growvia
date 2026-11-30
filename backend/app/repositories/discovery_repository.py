"""SQL discovery queries with strict privacy, suspension, block exclusion & pagination."""
import uuid

from sqlalchemy import and_, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.profile import Profile
from app.models.safety import SessionReview, SkillSession, UserBlock
from app.models.skill import Skill, UserSkill
from app.models.user import User


class DiscoveryRepository:
    """Queries eligible students, blocks, and SQL-computed session/review metrics."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def search_eligible_students(
        self,
        *,
        model_cls: type[Profile] | type[User],
        viewer: Profile | User | None,
        q: str | None = None,
        skill_id: uuid.UUID | None = None,
        skill_slug: str | None = None,
        college_id: uuid.UUID | None = None,
        state: str | None = None,
        city: str | None = None,
        proficiency: str | None = None,
        learning_format: str | None = None,
        min_availability_hours: int | None = None,
        require_teach_overlap_ids: set[uuid.UUID] | None = None,
        page: int = 1,
        page_size: int = 12,
        fetch_all_for_scoring: bool = False,
    ) -> tuple[list[Profile | User], int]:
        filters = [
            model_cls.is_active.is_(True),
            model_cls.is_suspended.is_(False),
        ]
        if hasattr(model_cls, "deleted_at"):
            filters.append(model_cls.deleted_at.is_(None))

        if viewer is not None:
            filters.append(model_cls.id != viewer.id)

            # Exclude users blocked by viewer or who blocked viewer
            blocked_either_way = exists(
                select(1).where(
                    or_(
                        and_(
                            UserBlock.blocker_id == viewer.id,
                            UserBlock.blocked_id == model_cls.id,
                        ),
                        and_(
                            UserBlock.blocker_id == model_cls.id,
                            UserBlock.blocked_id == viewer.id,
                        ),
                    )
                )
            )
            filters.append(~blocked_either_way)

            # Visibility: public OR same-college campus_only
            campus_clauses = []
            if viewer.college_id is not None:
                campus_clauses.append(model_cls.college_id == viewer.college_id)
            if viewer.college_name:
                campus_clauses.append(
                    func.lower(model_cls.college_name) == viewer.college_name.strip().lower()
                )

            if campus_clauses:
                filters.append(
                    or_(
                        model_cls.profile_visibility == "public",
                        and_(
                            model_cls.profile_visibility == "campus_only",
                            or_(*campus_clauses),
                        ),
                    )
                )
            else:
                filters.append(model_cls.profile_visibility == "public")
        else:
            filters.append(model_cls.profile_visibility == "public")

        if q and q.strip():
            term = f"%{q.strip()}%"
            filters.append(
                or_(
                    model_cls.full_name.ilike(term),
                    model_cls.username.ilike(term),
                    model_cls.college_name.ilike(term),
                    model_cls.bio.ilike(term),
                )
            )

        if college_id is not None:
            filters.append(model_cls.college_id == college_id)
        if state and state.strip():
            filters.append(func.lower(model_cls.state) == state.strip().lower())
        if city and city.strip():
            filters.append(func.lower(model_cls.city) == city.strip().lower())
        if learning_format and learning_format.strip():
            filters.append(model_cls.preferred_learning_format == learning_format.strip())
        if min_availability_hours is not None:
            filters.append(model_cls.weekly_availability_hours >= min_availability_hours)

        if skill_id is not None or (skill_slug and skill_slug.strip()) or proficiency:
            skill_conditions = [
                UserSkill.user_id == model_cls.id,
                UserSkill.direction == "teach",
            ]
            if skill_id is not None:
                skill_conditions.append(UserSkill.skill_id == skill_id)
            if proficiency and proficiency.strip():
                skill_conditions.append(UserSkill.proficiency == proficiency.strip())
            if skill_slug and skill_slug.strip():
                skill_conditions.append(
                    exists(
                        select(1).where(
                            Skill.id == UserSkill.skill_id,
                            func.lower(Skill.slug) == skill_slug.strip().lower(),
                        )
                    )
                )
            filters.append(exists(select(1).where(*skill_conditions)))

        if require_teach_overlap_ids:
            filters.append(
                exists(
                    select(1).where(
                        UserSkill.user_id == model_cls.id,
                        UserSkill.direction == "teach",
                        UserSkill.skill_id.in_(require_teach_overlap_ids),
                    )
                )
            )

        count_stmt = select(func.count()).select_from(model_cls).where(*filters)
        total = int((await self.session.execute(count_stmt)).scalar_one())

        stmt = (
            select(model_cls)
            .where(*filters)
            .order_by(model_cls.onboarding_completed.desc(), model_cls.last_active_at.desc())
        )
        if fetch_all_for_scoring:
            # Cap candidate pool for in-memory ranking to keep latency predictable
            stmt = stmt.limit(200)
        else:
            stmt = stmt.offset((page - 1) * page_size).limit(page_size)

        rows = list((await self.session.execute(stmt)).scalars().all())
        return rows, total

    async def get_session_and_review_metrics(
        self, user_ids: list[uuid.UUID]
    ) -> dict[uuid.UUID, dict]:
        if not user_ids:
            return {}
        metrics: dict[uuid.UUID, dict] = {
            uid: {
                "completed_sessions": 0,
                "negative_sessions": 0,
                "average_rating": None,
                "reviews_count": 0,
            }
            for uid in user_ids
        }

        sess_stmt = (
            select(
                SkillSession.mentor_id,
                SkillSession.status,
                func.count().label("cnt"),
            )
            .where(SkillSession.mentor_id.in_(user_ids))
            .group_by(SkillSession.mentor_id, SkillSession.status)
        )
        for uid, st, cnt in (await self.session.execute(sess_stmt)).all():
            if st == "completed":
                metrics[uid]["completed_sessions"] += int(cnt)
            elif st in {"no_show", "cancelled"}:
                metrics[uid]["negative_sessions"] += int(cnt)

        rev_stmt = (
            select(
                SessionReview.reviewee_id,
                func.avg(SessionReview.rating).label("avg_rating"),
                func.count().label("cnt"),
            )
            .where(SessionReview.reviewee_id.in_(user_ids))
            .group_by(SessionReview.reviewee_id)
        )
        for uid, avg_r, cnt in (await self.session.execute(rev_stmt)).all():
            metrics[uid]["average_rating"] = round(float(avg_r), 2) if avg_r is not None else None
            metrics[uid]["reviews_count"] = int(cnt)

        return metrics

    async def block_user(self, blocker_id: uuid.UUID, blocked_id: uuid.UUID) -> UserBlock:
        stmt = select(UserBlock).where(
            UserBlock.blocker_id == blocker_id,
            UserBlock.blocked_id == blocked_id,
        )
        existing = (await self.session.execute(stmt)).scalar_one_or_none()
        if existing is not None:
            return existing
        block = UserBlock(blocker_id=blocker_id, blocked_id=blocked_id)
        self.session.add(block)
        await self.session.flush()
        return block

    async def unblock_user(self, blocker_id: uuid.UUID, blocked_id: uuid.UUID) -> int:
        from sqlalchemy import delete

        stmt = delete(UserBlock).where(
            UserBlock.blocker_id == blocker_id,
            UserBlock.blocked_id == blocked_id,
        )
        res = await self.session.execute(stmt)
        return int(res.rowcount or 0)

    async def list_blocked_users(
        self, blocker_id: uuid.UUID, model_cls: type[Profile] | type[User]
    ) -> list[tuple[UserBlock, Profile | User | None]]:
        stmt = (
            select(UserBlock, model_cls)
            .outerjoin(model_cls, model_cls.id == UserBlock.blocked_id)
            .where(UserBlock.blocker_id == blocker_id)
            .order_by(UserBlock.created_at.desc())
        )
        return list((await self.session.execute(stmt)).all())
