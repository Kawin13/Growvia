"""College directory search and manual addition request service."""
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.models.college import College, CollegeRequest
from app.repositories.college_repository import CollegeRepository
from app.schemas.college import (
    CollegeFiltersResponse,
    CollegePublic,
    CollegeRequestCreate,
    CollegeRequestPublic,
    CollegeRequestReview,
)
from app.schemas.common import PaginatedResponse
from app.utils.pagination import compute_total_pages


class CollegeService:
    """Business logic for India-wide college discovery and addition requests."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = CollegeRepository(session)

    async def search_colleges(
        self,
        *,
        q: str | None = None,
        state: str | None = None,
        city: str | None = None,
        institution_type: str | None = None,
        verification_status: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedResponse[CollegePublic]:
        rows, total = await self.repo.search(
            q=q,
            state=state,
            city=city,
            institution_type=institution_type,
            verification_status=verification_status,
            page=page,
            page_size=page_size,
        )
        return PaginatedResponse[CollegePublic](
            items=[CollegePublic.model_validate(r) for r in rows],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=compute_total_pages(total, page_size),
        )

    async def get_filter_options(self, state: str | None = None) -> CollegeFiltersResponse:
        states, cities = await self.repo.list_filter_options(state=state)
        return CollegeFiltersResponse(states=states, cities=cities)

    async def submit_college_request(
        self, user_id: uuid.UUID, payload: CollegeRequestCreate
    ) -> CollegeRequestPublic:
        existing = await self.repo.find_existing_college(
            payload.college_name, payload.city, payload.state
        )
        if existing is not None:
            raise ConflictError("This college is already in the Growvia directory.")

        req = CollegeRequest(
            requested_by=user_id,
            college_name=" ".join(payload.college_name.split()),
            city=" ".join(payload.city.split()),
            state=" ".join(payload.state.split()),
            institution_type=payload.institution_type,
            official_website=payload.official_website,
            status="pending",
        )
        created = await self.repo.create_request(req)
        await self.session.commit()
        return CollegeRequestPublic.model_validate(created)

    async def list_my_requests(self, user_id: uuid.UUID) -> list[CollegeRequestPublic]:
        rows = await self.repo.list_requests_by_user(user_id)
        return [CollegeRequestPublic.model_validate(r) for r in rows]

    async def list_pending_requests(self) -> list[CollegeRequestPublic]:
        rows = await self.repo.list_pending_requests()
        return [CollegeRequestPublic.model_validate(r) for r in rows]

    async def review_request(
        self, request_id: uuid.UUID, reviewer_id: uuid.UUID, payload: CollegeRequestReview
    ) -> CollegeRequestPublic:
        req = await self.repo.get_request_by_id(request_id)
        if req is None:
            raise NotFoundError("College addition request not found.")

        req.status = payload.status
        req.reviewer_note = payload.reviewer_note
        req.reviewed_by = reviewer_id

        if payload.status == "approved":
            existing = await self.repo.find_existing_college(
                req.college_name, req.city, req.state
            )
            if existing is None:
                await self.repo.create_college(
                    College(
                        name=req.college_name,
                        city=req.city,
                        state=req.state,
                        institution_type=req.institution_type,
                        verification_status="verified",
                        created_by=req.requested_by,
                    )
                )

        await self.session.commit()
        await self.session.refresh(req)
        from app.repositories.request_repository import RequestRepository

        await RequestRepository(self.session).add_audit(
            entity_type="college_request",
            entity_id=req.id,
            actor_id=reviewer_id,
            action=payload.status,
            from_status="pending",
            to_status=payload.status,
            metadata={"college_name": req.college_name, "note": req.reviewer_note},
        )
        await self.session.commit()
        return CollegeRequestPublic.model_validate(req)
