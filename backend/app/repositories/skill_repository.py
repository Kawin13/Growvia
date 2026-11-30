"""Persistence repository for skill categories, canonical skills, and student user_skills."""
import re
import uuid

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.skill import Skill, SkillCategory, UserSkill


def slugify(text: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", text.strip().lower()).strip("-")
    return cleaned[:80] or "item"


class SkillRepository:
    """Encapsulates queries for skill categories, skills catalog, and user skill declarations."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_categories(self, include_inactive: bool = False) -> list[SkillCategory]:
        stmt = select(SkillCategory)
        if not include_inactive:
            stmt = stmt.where(SkillCategory.is_active.is_(True))
        stmt = stmt.order_by(SkillCategory.display_order.asc(), SkillCategory.name.asc())
        return list((await self.session.execute(stmt)).scalars().all())

    async def get_category_by_id(self, category_id: uuid.UUID) -> SkillCategory | None:
        stmt = select(SkillCategory).where(SkillCategory.id == category_id)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_category_by_slug_or_name(
        self, slug: str, name: str
    ) -> SkillCategory | None:
        stmt = select(SkillCategory).where(
            (func.lower(SkillCategory.slug) == slug.lower())
            | (func.lower(SkillCategory.name) == name.strip().lower())
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def create_category(self, category: SkillCategory) -> SkillCategory:
        self.session.add(category)
        await self.session.flush()
        await self.session.refresh(category)
        return category

    async def list_catalog(
        self,
        q: str | None = None,
        category: str | None = None,
        category_id: uuid.UUID | None = None,
        include_inactive: bool = False,
    ) -> list[Skill]:
        stmt = select(Skill)
        if not include_inactive:
            stmt = stmt.where(Skill.is_active.is_(True))
        if q and q.strip():
            stmt = stmt.where(Skill.name.ilike(f"%{q.strip()}%"))
        if category and category.strip():
            stmt = stmt.where(Skill.category == category.strip())
        if category_id is not None:
            stmt = stmt.where(Skill.category_id == category_id)
        stmt = stmt.order_by(Skill.name.asc())
        return list((await self.session.execute(stmt)).scalars().all())

    async def get_skill_by_id(self, skill_id: uuid.UUID) -> Skill | None:
        stmt = select(Skill).where(Skill.id == skill_id)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_skill_by_slug_or_name(self, slug: str, name: str) -> Skill | None:
        stmt = select(Skill).where(
            (func.lower(Skill.slug) == slug.lower())
            | (func.lower(Skill.name) == name.strip().lower())
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def create_skill(self, skill: Skill) -> Skill:
        self.session.add(skill)
        await self.session.flush()
        await self.session.refresh(skill)
        return skill

    async def get_skills_by_ids(self, skill_ids: set[uuid.UUID]) -> dict[uuid.UUID, Skill]:
        if not skill_ids:
            return {}
        stmt = select(Skill).where(Skill.id.in_(skill_ids), Skill.is_active.is_(True))
        rows = (await self.session.execute(stmt)).scalars().all()
        return {row.id: row for row in rows}

    async def list_user_skills(self, user_id: uuid.UUID) -> list[UserSkill]:
        stmt = (
            select(UserSkill)
            .where(UserSkill.user_id == user_id)
            .order_by(UserSkill.direction.asc(), UserSkill.created_at.asc())
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def list_user_skills_batch(
        self, user_ids: list[uuid.UUID]
    ) -> dict[uuid.UUID, list[UserSkill]]:
        if not user_ids:
            return {}
        stmt = (
            select(UserSkill)
            .where(UserSkill.user_id.in_(user_ids))
            .order_by(UserSkill.direction.asc(), UserSkill.created_at.asc())
        )
        rows = (await self.session.execute(stmt)).scalars().all()
        grouped: dict[uuid.UUID, list[UserSkill]] = {uid: [] for uid in user_ids}
        for row in rows:
            grouped.setdefault(row.user_id, []).append(row)
        return grouped

    async def upsert_user_skill(
        self,
        user_id: uuid.UUID,
        skill_id: uuid.UUID,
        direction: str,
        proficiency: str,
    ) -> UserSkill:
        stmt = select(UserSkill).where(
            UserSkill.user_id == user_id,
            UserSkill.skill_id == skill_id,
            UserSkill.direction == direction,
        )
        existing = (await self.session.execute(stmt)).scalar_one_or_none()
        if existing is not None:
            existing.proficiency = proficiency
            await self.session.flush()
            await self.session.refresh(existing)
            return existing

        record = UserSkill(
            user_id=user_id,
            skill_id=skill_id,
            direction=direction,
            proficiency=proficiency,
        )
        self.session.add(record)
        await self.session.flush()
        await self.session.refresh(record)
        return record

    async def replace_user_skills(
        self,
        user_id: uuid.UUID,
        items: list[tuple[uuid.UUID, str, str]],
    ) -> list[UserSkill]:
        await self.session.execute(delete(UserSkill).where(UserSkill.user_id == user_id))
        seen: set[tuple[uuid.UUID, str]] = set()
        for skill_id, direction, proficiency in items:
            if (skill_id, direction) in seen:
                continue
            seen.add((skill_id, direction))
            self.session.add(
                UserSkill(
                    user_id=user_id,
                    skill_id=skill_id,
                    direction=direction,
                    proficiency=proficiency,
                )
            )
        await self.session.flush()
        return await self.list_user_skills(user_id)

    async def delete_user_skill(self, user_id: uuid.UUID, user_skill_id: uuid.UUID) -> int:
        stmt = delete(UserSkill).where(
            UserSkill.id == user_skill_id,
            UserSkill.user_id == user_id,
        )
        result = await self.session.execute(stmt)
        return int(result.rowcount or 0)
