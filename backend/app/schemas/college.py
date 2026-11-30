"""College search, directory, and manual addition request schemas."""
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

InstitutionType = Literal[
    "engineering",
    "university",
    "management",
    "design",
    "arts_science",
    "medical",
    "polytechnic",
    "other",
]


class CollegePublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    short_name: str | None = None
    city: str
    state: str
    institution_type: str
    verification_status: str


class CollegeFiltersResponse(BaseModel):
    states: list[str]
    cities: list[str]


class CollegeRequestCreate(BaseModel):
    college_name: str = Field(min_length=3, max_length=255)
    city: str = Field(min_length=2, max_length=100)
    state: str = Field(min_length=2, max_length=100)
    institution_type: InstitutionType = "university"
    official_website: str | None = Field(default=None, max_length=300)

    @field_validator("official_website")
    @classmethod
    def validate_website(cls, value: str | None) -> str | None:
        if not value or not value.strip():
            return None
        cleaned = value.strip()
        if not (cleaned.startswith("https://") or cleaned.startswith("http://")):
            raise ValueError("Official website URL must start with http:// or https://")
        return cleaned


class CollegeRequestPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    requested_by: uuid.UUID
    college_name: str
    city: str
    state: str
    institution_type: str
    official_website: str | None = None
    status: str
    reviewer_note: str | None = None
    created_at: datetime


class CollegeRequestReview(BaseModel):
    status: Literal["approved", "rejected"]
    reviewer_note: str | None = Field(default=None, max_length=500)
