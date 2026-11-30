"""Skill category, catalog, and student skill management service."""
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.models.skill import Skill, SkillCategory
from app.repositories.skill_repository import SkillRepository, slugify
from app.schemas.skill import (
    SkillAdminCreate,
    SkillAdminUpdate,
    SkillCategoryCreate,
    SkillCategoryPublic,
    SkillCategoryUpdate,
    SkillPublic,
    UserSkillBulkUpdate,
    UserSkillCreate,
    UserSkillPublic,
)


class SkillService:
    """Manages admin-configurable categories, canonical skills, and student skill lists."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = SkillRepository(session)

    async def list_categories(self, include_inactive: bool = False) -> list[SkillCategoryPublic]:
        rows = await self.repo.list_categories(include_inactive=include_inactive)
        return [SkillCategoryPublic.model_validate(r) for r in rows]

    async def create_category(self, payload: SkillCategoryCreate) -> SkillCategoryPublic:
        slug = slugify(payload.slug or payload.name)
        existing = await self.repo.get_category_by_slug_or_name(slug, payload.name)
        if existing is not None:
            raise ConflictError("A skill category with this name or slug already exists.")
        cat = SkillCategory(
            slug=slug,
            name=" ".join(payload.name.split()),
            description=payload.description.strip() if payload.description else None,
            display_order=payload.display_order,
        )
        created = await self.repo.create_category(cat)
        await self.session.commit()
        return SkillCategoryPublic.model_validate(created)

    async def update_category(
        self, category_id: uuid.UUID, payload: SkillCategoryUpdate
    ) -> SkillCategoryPublic:
        cat = await self.repo.get_category_by_id(category_id)
        if cat is None:
            raise NotFoundError("Skill category not found.")
        if payload.name is not None:
            cat.name = " ".join(payload.name.split())
        if payload.description is not None:
            cat.description = payload.description.strip() or None
        if payload.display_order is not None:
            cat.display_order = payload.display_order
        if payload.is_active is not None:
            cat.is_active = payload.is_active
        await self.session.commit()
        await self.session.refresh(cat)
        return SkillCategoryPublic.model_validate(cat)

    async def list_skills(
        self,
        q: str | None = None,
        category: str | None = None,
        category_id: uuid.UUID | None = None,
        include_inactive: bool = False,
    ) -> list[SkillPublic]:
        rows = await self.repo.list_catalog(
            q=q,
            category=category,
            category_id=category_id,
            include_inactive=include_inactive,
        )
        return [SkillPublic.model_validate(r) for r in rows]

    async def create_skill(self, payload: SkillAdminCreate) -> SkillPublic:
        cat = await self.repo.get_category_by_id(payload.category_id)
        if cat is None:
            raise NotFoundError("Selected skill category does not exist.")
        slug = slugify(payload.slug or payload.name)
        existing = await self.repo.get_skill_by_slug_or_name(slug, payload.name)
        if existing is not None:
            raise ConflictError("A skill with this name or slug already exists.")

        skill = Skill(
            slug=slug,
            name=" ".join(payload.name.split()),
            category=cat.slug,
            category_id=cat.id,
            description=payload.description.strip() if payload.description else None,
            is_active=True,
        )
        created = await self.repo.create_skill(skill)
        await self.session.commit()
        return SkillPublic.model_validate(created)

    async def update_skill(
        self, skill_id: uuid.UUID, payload: SkillAdminUpdate
    ) -> SkillPublic:
        skill = await self.repo.get_skill_by_id(skill_id)
        if skill is None:
            raise NotFoundError("Skill not found.")
        if payload.name is not None:
            skill.name = " ".join(payload.name.split())
        if payload.category_id is not None:
            cat = await self.repo.get_category_by_id(payload.category_id)
            if cat is None:
                raise NotFoundError("Selected skill category does not exist.")
            skill.category_id = cat.id
            skill.category = cat.slug
        if payload.description is not None:
            skill.description = payload.description.strip() or None
        if payload.is_active is not None:
            skill.is_active = payload.is_active
        await self.session.commit()
        await self.session.refresh(skill)
        return SkillPublic.model_validate(skill)

    async def list_user_skills(self, user_id: uuid.UUID) -> list[UserSkillPublic]:
        rows = await self.repo.list_user_skills(user_id)
        return [UserSkillPublic.model_validate(r) for r in rows]

    async def add_or_update_user_skill(
        self, user_id: uuid.UUID, payload: UserSkillCreate
    ) -> UserSkillPublic:
        found = await self.repo.get_skills_by_ids({payload.skill_id})
        if payload.skill_id not in found:
            raise NotFoundError("Selected skill does not exist.")

        record = await self.repo.upsert_user_skill(
            user_id=user_id,
            skill_id=payload.skill_id,
            direction=payload.direction,
            proficiency=payload.proficiency,
        )
        await self.session.commit()
        await self.session.refresh(record)
        return UserSkillPublic.model_validate(record)

    async def replace_user_skills(
        self, user_id: uuid.UUID, payload: UserSkillBulkUpdate
    ) -> list[UserSkillPublic]:
        requested_ids = {item.skill_id for item in payload.skills}
        valid_skills = await self.repo.get_skills_by_ids(requested_ids)
        missing = requested_ids - set(valid_skills.keys())
        if missing:
            raise NotFoundError("One or more selected skills do not exist.")

        triples = [
            (item.skill_id, item.direction, item.proficiency) for item in payload.skills
        ]
        rows = await self.repo.replace_user_skills(user_id, triples)
        await self.session.commit()
        return [UserSkillPublic.model_validate(r) for r in rows]

    async def delete_user_skill(self, user_id: uuid.UUID, user_skill_id: uuid.UUID) -> None:
        deleted = await self.repo.delete_user_skill(user_id, user_skill_id)
        if deleted == 0:
            raise NotFoundError("Skill assignment not found.")
        await self.session.commit()
