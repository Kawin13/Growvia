"""Persistence repository for colleges and manual college addition requests."""
import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.college import College, CollegeRequest


class CollegeRepository:
    """Encapsulates queries for Indian college search and manual requests."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, college_id: uuid.UUID) -> College | None:
        stmt = select(College).where(College.id == college_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def search(
        self,
        *,
        q: str | None = None,
        state: str | None = None,
        city: str | None = None,
        institution_type: str | None = None,
        verification_status: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[College], int]:
        filters = []
        if q and q.strip():
            term = f"%{q.strip()}%"
            filters.append(
                or_(
                    College.name.ilike(term),
                    College.short_name.ilike(term),
                    College.city.ilike(term),
                    College.state.ilike(term),
                )
            )
        if state and state.strip():
            filters.append(func.lower(College.state) == state.strip().lower())
        if city and city.strip():
            filters.append(func.lower(College.city) == city.strip().lower())
        if institution_type and institution_type.strip():
            filters.append(College.institution_type == institution_type.strip())
        if verification_status and verification_status.strip():
            filters.append(College.verification_status == verification_status.strip())

        count_stmt = select(func.count()).select_from(College)
        items_stmt = select(College)
        if filters:
            count_stmt = count_stmt.where(*filters)
            items_stmt = items_stmt.where(*filters)

        total = int((await self.session.execute(count_stmt)).scalar_one())
        items_stmt = (
            items_stmt.order_by(College.name.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = list((await self.session.execute(items_stmt)).scalars().all())
        return rows, total

    async def list_filter_options(self, state: str | None = None) -> tuple[list[str], list[str]]:
        states_stmt = select(func.distinct(College.state)).order_by(College.state.asc())
        states = [row for row in (await self.session.execute(states_stmt)).scalars().all() if row]

        cities_stmt = select(func.distinct(College.city))
        if state and state.strip():
            cities_stmt = cities_stmt.where(func.lower(College.state) == state.strip().lower())
        cities_stmt = cities_stmt.order_by(College.city.asc())
        cities = [row for row in (await self.session.execute(cities_stmt)).scalars().all() if row]
        return states, cities

    async def create_request(self, req: CollegeRequest) -> CollegeRequest:
        self.session.add(req)
        await self.session.flush()
        await self.session.refresh(req)
        return req

    async def list_requests_by_user(self, user_id: uuid.UUID) -> list[CollegeRequest]:
        stmt = (
            select(CollegeRequest)
            .where(CollegeRequest.requested_by == user_id)
            .order_by(CollegeRequest.created_at.desc())
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def list_pending_requests(self) -> list[CollegeRequest]:
        stmt = (
            select(CollegeRequest)
            .where(CollegeRequest.status == "pending")
            .order_by(CollegeRequest.created_at.asc())
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def get_request_by_id(self, request_id: uuid.UUID) -> CollegeRequest | None:
        stmt = select(CollegeRequest).where(CollegeRequest.id == request_id)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def find_existing_college(self, name: str, city: str, state: str) -> College | None:
        stmt = select(College).where(
            func.lower(College.name) == name.strip().lower(),
            func.lower(College.city) == city.strip().lower(),
            func.lower(College.state) == state.strip().lower(),
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def create_college(self, college: College) -> College:
        self.session.add(college)
        await self.session.flush()
        await self.session.refresh(college)
        return college
