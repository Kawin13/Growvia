"""Public student profile visibility & profile serialization service."""
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenError, NotFoundError
from app.models.profile import Profile
from app.models.safety import UserBlock
from app.models.user import User
from app.repositories.college_repository import CollegeRepository
from app.repositories.discovery_repository import DiscoveryRepository
from app.repositories.profile_repository import ProfileRepository
from app.repositories.skill_repository import SkillRepository
from app.repositories.user_repository import UserRepository
from app.schemas.skill import UserSkillPublic
from app.schemas.user import ProfileUpdateRequest, PublicStudentProfile


class ProfileService:
    """Handles profile updates, college association, and visibility-aware public profiles."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.profiles = ProfileRepository(session)
        self.users = UserRepository(session)
        self.colleges = CollegeRepository(session)
        self.skills = SkillRepository(session)
        self.discovery = DiscoveryRepository(session)

    async def update_target_profile(
        self, target: User | Profile, payload: ProfileUpdateRequest
    ) -> None:
        if payload.full_name is not None:
            target.full_name = " ".join(payload.full_name.split())
        if "avatar_url" in payload.model_fields_set:
            target.avatar_url = payload.avatar_url
        if payload.college_id is not None:
            college = await self.colleges.get_by_id(payload.college_id)
            if college is None:
                raise NotFoundError("Selected college was not found.")
            target.college_id = college.id
            target.college_name = college.name
            if payload.city is None:
                target.city = college.city
            if payload.state is None:
                target.state = college.state
        elif payload.college_name is not None:
            target.college_name = payload.college_name.strip() or None

        if payload.degree is not None:
            target.degree = payload.degree.strip() or None
        if payload.branch is not None:
            target.branch = payload.branch.strip() or None
        if payload.current_academic_year is not None:
            target.current_academic_year = payload.current_academic_year
        if payload.graduation_year is not None:
            target.graduation_year = payload.graduation_year
        if payload.city is not None:
            target.city = payload.city.strip() or None
        if payload.state is not None:
            target.state = payload.state.strip() or None
        if payload.preferred_language is not None:
            target.preferred_language = payload.preferred_language.strip() or "English"
        if payload.bio is not None:
            target.bio = payload.bio.strip() or None
        if payload.learning_goals is not None:
            target.learning_goals = payload.learning_goals.strip() or None
        if payload.preferred_learning_format is not None:
            target.preferred_learning_format = payload.preferred_learning_format
        if payload.weekly_availability_hours is not None:
            target.weekly_availability_hours = payload.weekly_availability_hours
        if payload.availability_notes is not None:
            target.availability_notes = payload.availability_notes.strip() or None
        if payload.profile_visibility is not None:
            target.profile_visibility = payload.profile_visibility
        if payload.onboarding_completed is not None:
            target.onboarding_completed = payload.onboarding_completed

    async def get_public_profile(
        self,
        username: str,
        viewer: User | Profile | None,
        use_supabase_profiles: bool,
    ) -> PublicStudentProfile:
        target: User | Profile | None = (
            await self.profiles.get_by_username(username)
            if use_supabase_profiles
            else await self.users.get_by_username(username)
        )
        if target is None or not target.is_active or target.is_suspended:
            raise NotFoundError("Student profile not found.")

        is_owner = viewer is not None and viewer.id == target.id
        if viewer is not None and not is_owner:
            block_stmt = select(UserBlock).where(
                or_(
                    and_(UserBlock.blocker_id == viewer.id, UserBlock.blocked_id == target.id),
                    and_(UserBlock.blocker_id == target.id, UserBlock.blocked_id == viewer.id),
                )
            )
            if (await self.session.execute(block_stmt)).scalar_one_or_none() is not None:
                raise NotFoundError("Student profile not found.")

        if target.profile_visibility == "private" and not is_owner:
            raise ForbiddenError("This student profile is private.")

        if target.profile_visibility == "campus_only" and not is_owner:
            if viewer is None:
                raise ForbiddenError("Sign in with a verified campus profile to view this student.")
            same_college_id = (
                target.college_id is not None and viewer.college_id == target.college_id
            )
            same_college_name = (
                bool(target.college_name)
                and bool(viewer.college_name)
                and target.college_name.strip().lower() == viewer.college_name.strip().lower()
            )
            if not (same_college_id or same_college_name):
                raise ForbiddenError("This profile is visible only to peers from the same college.")

        user_skills = await self.skills.list_user_skills(target.id)
        offered = [
            UserSkillPublic.model_validate(s) for s in user_skills if s.direction == "teach"
        ]
        wanted = [
            UserSkillPublic.model_validate(s) for s in user_skills if s.direction == "learn"
        ]

        metrics_map = await self.discovery.get_session_and_review_metrics([target.id])
        metrics = metrics_map.get(target.id, {})

        from app.models.reputation import PortfolioItem, UserBadge

        badge_rows = list(
            (
                await self.session.execute(
                    select(UserBadge).where(UserBadge.user_id == target.id)
                )
            )
            .scalars()
            .all()
        )
        project_rows = list(
            (
                await self.session.execute(
                    select(PortfolioItem)
                    .where(
                        PortfolioItem.user_id == target.id,
                        PortfolioItem.item_type == "project",
                        PortfolioItem.is_public.is_(True),
                    )
                    .order_by(PortfolioItem.created_at.desc())
                )
            )
            .scalars()
            .all()
        )

        achievements: list[str] = []
        if target.email_verified:
            achievements.append("Verified Email Identity")
        if target.college_verified:
            achievements.append("Verified Campus Member")
        if target.onboarding_completed:
            achievements.append("Completed Growvia Onboarding")
        if len(offered) >= 1 and len(wanted) >= 1:
            achievements.append("Peer Skill Exchanger")
        for ub in badge_rows:
            if ub.badge is not None:
                achievements.append(f"Badge: {ub.badge.name}")

        projects_payload = [
            {
                "id": str(item.id),
                "title": item.title,
                "description": item.description,
                "external_url": item.external_url,
                "verification_status": item.verification_status,
            }
            for item in project_rows
        ]

        return PublicStudentProfile(
            id=target.id,
            username=target.username,
            full_name=target.full_name,
            avatar_url=target.avatar_url,
            college_id=target.college_id,
            college_name=target.college_name,
            college_verified=target.college_verified,
            degree=target.degree,
            branch=target.branch,
            current_academic_year=target.current_academic_year,
            graduation_year=target.graduation_year,
            city=target.city,
            state=target.state,
            preferred_language=target.preferred_language,
            bio=target.bio,
            learning_goals=target.learning_goals,
            preferred_learning_format=target.preferred_learning_format,  # type: ignore[arg-type]
            weekly_availability_hours=target.weekly_availability_hours,
            availability_notes=target.availability_notes,
            profile_visibility=target.profile_visibility,  # type: ignore[arg-type]
            skills_offered=offered,
            skills_wanted=wanted,
            verified_contributions_count=metrics.get("completed_sessions", 0),
            projects=projects_payload,
            average_rating=metrics.get("average_rating"),
            reviews_count=metrics.get("reviews_count", 0),
            achievements=achievements,
            created_at=target.created_at,
        )
