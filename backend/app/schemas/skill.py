"""Skill category, catalog, and student skill assignment schemas."""
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

SkillDirection = Literal["teach", "learn"]
SkillProficiency = Literal["beginner", "intermediate", "advanced"]


class SkillCategoryPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slug: str
    name: str
    description: str | None = None
    display_order: int = 0
    is_active: bool = True


class SkillCategoryCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    slug: str | None = Field(default=None, min_length=2, max_length=80)
    description: str | None = Field(default=None, max_length=300)
    display_order: int = Field(default=0, ge=0, le=999)


class SkillCategoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=300)
    display_order: int | None = Field(default=None, ge=0, le=999)
    is_active: bool | None = None


class SkillPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slug: str
    name: str
    category: str
    category_id: uuid.UUID | None = None
    description: str | None = None
    is_active: bool = True


class SkillAdminCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    slug: str | None = Field(default=None, min_length=1, max_length=80)
    category_id: uuid.UUID
    description: str | None = Field(default=None, max_length=300)


class SkillAdminUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    category_id: uuid.UUID | None = None
    description: str | None = Field(default=None, max_length=300)
    is_active: bool | None = None


class UserSkillCreate(BaseModel):
    skill_id: uuid.UUID
    direction: SkillDirection
    proficiency: SkillProficiency


class UserSkillBulkUpdate(BaseModel):
    skills: list[UserSkillCreate] = Field(max_length=50)


class UserSkillPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    skill_id: uuid.UUID
    direction: SkillDirection
    proficiency: SkillProficiency
    skill: SkillPublic
    created_at: datetime
