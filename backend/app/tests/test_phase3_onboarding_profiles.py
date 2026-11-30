"""Phase 3 tests: colleges search/requests, skill assignments, onboarding & profile visibility."""
import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.college import College
from app.models.skill import Skill
from app.models.user import User, UserRole
from app.tests.conftest import InMemoryOutboxEmailService


async def _seed_colleges_and_skills(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> tuple[College, College, Skill, Skill]:
    async with db_session_factory() as db:
        c1 = College(
            name="Indian Institute of Technology Madras",
            short_name="IIT Madras",
            city="Chennai",
            state="Tamil Nadu",
            institution_type="engineering",
            verification_status="verified",
        )
        c2 = College(
            name="National Institute of Technology Karnataka, Surathkal",
            short_name="NIT Surathkal",
            city="Mangaluru",
            state="Karnataka",
            institution_type="engineering",
            verification_status="verified",
        )
        s1 = Skill(slug="python", name="Python", category="software_engineering")
        s2 = Skill(slug="figma", name="Figma", category="design_ux")
        db.add_all([c1, c2, s1, s2])
        await db.commit()
        await db.refresh(c1)
        await db.refresh(c2)
        await db.refresh(s1)
        await db.refresh(s2)
        return c1, c2, s1, s2


@pytest.mark.asyncio
async def test_colleges_search_filters_and_manual_requests(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
    outbox: InMemoryOutboxEmailService,  # noqa: ARG001
) -> None:
    await _seed_colleges_and_skills(db_session_factory)

    # Search with state & city filters
    res_tn = await client.get("/api/v1/colleges?state=Tamil%20Nadu&city=Chennai")
    assert res_tn.status_code == 200
    assert res_tn.json()["total"] == 1
    assert res_tn.json()["items"][0]["short_name"] == "IIT Madras"

    # Non-existent query returns empty results (never fake colleges)
    res_none = await client.get("/api/v1/colleges?q=NonExistentCollegeXYZ")
    assert res_none.status_code == 200
    assert res_none.json()["total"] == 0
    assert res_none.json()["items"] == []

    # Distinct filters endpoint
    filters_res = await client.get("/api/v1/colleges/filters")
    assert filters_res.status_code == 200
    assert "Tamil Nadu" in filters_res.json()["states"]
    assert "Karnataka" in filters_res.json()["states"]

    # Student registers and submits a manual college request
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Karthik Raj",
            "username": "karthik_r",
            "email": "karthik@psgtech.ac.in",
            "password": "KarthikPassword#2026",
        },
    )
    token = reg.json()["access_token"]

    req_res = await client.post(
        "/api/v1/colleges/requests",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "college_name": "PSG College of Technology",
            "city": "Coimbatore",
            "state": "Tamil Nadu",
            "institution_type": "engineering",
            "official_website": "https://www.psgtech.edu",
        },
    )
    assert req_res.status_code == 201
    req_id = req_res.json()["id"]
    assert req_res.json()["status"] == "pending"

    # Student cannot approve own request
    forbidden_review = await client.post(
        f"/api/v1/colleges/requests/{req_id}/review",
        headers={"Authorization": f"Bearer {token}"},
        json={"status": "approved"},
    )
    assert forbidden_review.status_code == 403

    # Promote to moderator and approve -> college added to directory
    async with db_session_factory() as db:
        u = (
            await db.execute(select(User).where(User.email == "karthik@psgtech.ac.in"))
        ).scalar_one()
        u.role = UserRole.MODERATOR.value
        await db.commit()

    mod_review = await client.post(
        f"/api/v1/colleges/requests/{req_id}/review",
        headers={"Authorization": f"Bearer {token}"},
        json={"status": "approved", "reviewer_note": "Verified official institution."},
    )
    assert mod_review.status_code == 200
    assert mod_review.json()["status"] == "approved"

    psg_search = await client.get("/api/v1/colleges?q=PSG")
    assert psg_search.status_code == 200
    assert psg_search.json()["total"] == 1


@pytest.mark.asyncio
async def test_onboarding_skills_persistence_and_visibility_controls(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
    outbox: InMemoryOutboxEmailService,  # noqa: ARG001
) -> None:
    iitm, nitk, python_skill, figma_skill = await _seed_colleges_and_skills(db_session_factory)

    # Register student 1 (IITM)
    reg1 = await client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Sneha Krishnan",
            "username": "sneha_k",
            "email": "sneha@smail.iitm.ac.in",
            "password": "SnehaPassword#2026",
        },
    )
    token1 = reg1.json()["access_token"]

    # Invalid avatar URL rejected
    bad_patch = await client.patch(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {token1}"},
        json={"avatar_url": "javascript:alert(1)"},
    )
    assert bad_patch.status_code == 422

    # Complete full Phase 3 onboarding
    patch1 = await client.patch(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {token1}"},
        json={
            "college_id": str(iitm.id),
            "degree": "B.Tech",
            "branch": "Computer Science",
            "current_academic_year": 3,
            "graduation_year": 2027,
            "preferred_language": "English",
            "bio": "Building backend systems and learning UI craft.",
            "learning_goals": "Master product prototyping in Figma.",
            "preferred_learning_format": "one_on_one",
            "weekly_availability_hours": 6,
            "availability_notes": "Weekends 4–7 PM IST",
            "profile_visibility": "public",
            "avatar_url": "https://example.com/sneha.png",
            "onboarding_completed": True,
        },
    )
    assert patch1.status_code == 200
    p1_data = patch1.json()
    assert p1_data["college_name"] == "Indian Institute of Technology Madras"
    assert p1_data["city"] == "Chennai"
    assert p1_data["state"] == "Tamil Nadu"
    assert p1_data["current_academic_year"] == 3
    assert p1_data["weekly_availability_hours"] == 6

    # Save teach + learn skills
    skills_res = await client.put(
        "/api/v1/users/me/skills",
        headers={"Authorization": f"Bearer {token1}"},
        json={
            "skills": [
                {
                    "skill_id": str(python_skill.id),
                    "direction": "teach",
                    "proficiency": "advanced",
                },
                {
                    "skill_id": str(figma_skill.id),
                    "direction": "learn",
                    "proficiency": "beginner",
                },
            ]
        },
    )
    assert skills_res.status_code == 200
    assert len(skills_res.json()) == 2

    # Re-login and verify PostgreSQL persistence across sessions
    client.cookies.clear()
    login1 = await client.post(
        "/api/v1/auth/login",
        json={"email": "sneha@smail.iitm.ac.in", "password": "SnehaPassword#2026"},
    )
    assert login1.status_code == 200
    me_after = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {login1.json()['access_token']}"},
    )
    assert me_after.status_code == 200
    assert len(me_after.json()["skills_offered"]) == 1
    assert len(me_after.json()["skills_wanted"]) == 1
    assert me_after.json()["onboarding_completed"] is True

    # Public profile protects private email
    pub_res = await client.get("/api/v1/profiles/sneha_k")
    assert pub_res.status_code == 200
    pub = pub_res.json()
    assert "email" not in pub
    assert pub["college_name"] == "Indian Institute of Technology Madras"
    assert pub["skills_offered"][0]["skill"]["name"] == "Python"
    assert pub["skills_wanted"][0]["skill"]["name"] == "Figma"
    assert "Completed Growvia Onboarding" in pub["achievements"]

    # Register student 2 (NITK - different college) & student 3 (IITM - same college)
    reg2 = await client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Vikram Rao",
            "username": "vikram_nitk",
            "email": "vikram@nitk.edu.in",
            "password": "VikramPassword#2026",
        },
    )
    token2 = reg2.json()["access_token"]
    await client.patch(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {token2}"},
        json={"college_id": str(nitk.id)},
    )

    # Student 2 cannot delete student 1's skill (authorization enforcement)
    sneha_skill_id = skills_res.json()[0]["id"]
    unauth_del = await client.delete(
        f"/api/v1/users/me/skills/{sneha_skill_id}",
        headers={"Authorization": f"Bearer {token2}"},
    )
    assert unauth_del.status_code == 404

    # Switch Sneha's visibility to campus_only
    await client.patch(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {token1}"},
        json={"profile_visibility": "campus_only"},
    )
    assert (await client.get("/api/v1/profiles/sneha_k")).status_code == 403
    assert (
        await client.get(
            "/api/v1/profiles/sneha_k", headers={"Authorization": f"Bearer {token2}"}
        )
    ).status_code == 403

    # Same-college student CAN view campus_only profile
    reg3 = await client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Arjun S",
            "username": "arjun_iitm",
            "email": "arjun@smail.iitm.ac.in",
            "password": "ArjunPassword#2026",
        },
    )
    token3 = reg3.json()["access_token"]
    await client.patch(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {token3}"},
        json={"college_id": str(iitm.id)},
    )
    assert (
        await client.get(
            "/api/v1/profiles/sneha_k", headers={"Authorization": f"Bearer {token3}"}
        )
    ).status_code == 200

    # Private visibility blocks even same-college peers, allows owner
    await client.patch(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {token1}"},
        json={"profile_visibility": "private"},
    )
    assert (
        await client.get(
            "/api/v1/profiles/sneha_k", headers={"Authorization": f"Bearer {token3}"}
        )
    ).status_code == 403
    assert (
        await client.get(
            "/api/v1/profiles/sneha_k", headers={"Authorization": f"Bearer {token1}"}
        )
    ).status_code == 200
    assert uuid.UUID(sneha_skill_id)
