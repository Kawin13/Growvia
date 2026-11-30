"""Phase 4 acceptance tests: catalogue, discovery filters, matching, blocks & privacy."""
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.college import College
from app.models.safety import SessionReview, SkillSession
from app.models.skill import Skill, SkillCategory
from app.models.user import User, UserRole


async def _register_student(
    client: AsyncClient,
    *,
    full_name: str,
    username: str,
    email: str,
) -> tuple[str, str]:
    res = await client.post(
        "/api/v1/auth/register",
        json={
            "full_name": full_name,
            "username": username,
            "email": email,
            "password": "GrowviaPass#2026!",
        },
    )
    assert res.status_code == 201, res.text
    data = res.json()
    return data["access_token"], data["user"]["id"]


async def _complete_profile_and_skills(
    client: AsyncClient,
    token: str,
    *,
    profile_payload: dict,
    skills: list[dict],
) -> None:
    prof_res = await client.patch(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {token}"},
        json={**profile_payload, "onboarding_completed": True},
    )
    assert prof_res.status_code == 200, prof_res.text

    skills_res = await client.put(
        "/api/v1/users/me/skills",
        headers={"Authorization": f"Bearer {token}"},
        json={"skills": skills},
    )
    assert skills_res.status_code == 200, skills_res.text


async def _setup_catalog_and_colleges(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> dict[str, object]:
    async with db_session_factory() as db:
        c_iitm = College(
            name="Indian Institute of Technology Madras",
            short_name="IIT Madras",
            city="Chennai",
            state="Tamil Nadu",
            institution_type="engineering",
            verification_status="verified",
        )
        c_nitt = College(
            name="National Institute of Technology Karnataka",
            short_name="NIT Surathkal",
            city="Mangaluru",
            state="Karnataka",
            institution_type="engineering",
            verification_status="verified",
        )
        db.add_all([c_iitm, c_nitt])
        await db.flush()

        cat_prog = SkillCategory(
            slug="programming",
            name="Programming",
            description="Programming & CS fundamentals",
            display_order=1,
        )
        cat_ai = SkillCategory(
            slug="ai-ml",
            name="AI and Machine Learning",
            description="ML & LLMs",
            display_order=2,
        )
        cat_apt = SkillCategory(
            slug="aptitude",
            name="Aptitude",
            description="Placement problem solving",
            display_order=3,
        )
        db.add_all([cat_prog, cat_ai, cat_apt])
        await db.flush()

        s_py = Skill(
            slug="python",
            name="Python",
            category=cat_prog.slug,
            category_id=cat_prog.id,
        )
        s_ml = Skill(
            slug="machine-learning",
            name="Machine Learning",
            category=cat_ai.slug,
            category_id=cat_ai.id,
        )
        s_quant = Skill(
            slug="quantitative-aptitude",
            name="Quantitative Aptitude",
            category=cat_apt.slug,
            category_id=cat_apt.id,
        )
        db.add_all([s_py, s_ml, s_quant])
        await db.commit()
        return {
            "c_iitm_id": str(c_iitm.id),
            "c_nitt_id": str(c_nitt.id),
            "cat_prog_id": str(cat_prog.id),
            "s_py_id": str(s_py.id),
            "s_ml_id": str(s_ml.id),
            "s_quant_id": str(s_quant.id),
        }


@pytest.mark.asyncio
async def test_admin_skill_catalogue_management_and_authorization(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    await _setup_catalog_and_colleges(db_session_factory)
    student_token, _ = await _register_student(
        client,
        full_name="Regular Student",
        username="reg_student",
        email="reg_student@example.com",
    )
    admin_token, admin_id = await _register_student(
        client,
        full_name="Catalog Admin",
        username="cat_admin",
        email="cat_admin@example.com",
    )

    forbidden = await client.post(
        "/api/v1/admin/skill-categories",
        headers={"Authorization": f"Bearer {student_token}"},
        json={"name": "Unauthorized Category"},
    )
    assert forbidden.status_code == 403

    async with db_session_factory() as db:
        admin_user = (
            await db.execute(select(User).where(User.id == uuid.UUID(admin_id)))
        ).scalar_one()
        admin_user.role = UserRole.ADMIN.value
        await db.commit()

    cat_res = await client.post(
        "/api/v1/admin/skill-categories",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "name": "Cybersecurity",
            "description": "Security engineering",
            "display_order": 5,
        },
    )
    assert cat_res.status_code == 201, cat_res.text
    new_cat_id = cat_res.json()["id"]

    skill_res = await client.post(
        "/api/v1/admin/skills",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "name": "Penetration Testing",
            "category_id": new_cat_id,
            "description": "Ethical web & API testing",
        },
    )
    assert skill_res.status_code == 201, skill_res.text
    new_skill_id = skill_res.json()["id"]

    cats_pub = await client.get("/api/v1/skills/categories")
    assert cats_pub.status_code == 200
    assert any(c["name"] == "Cybersecurity" for c in cats_pub.json())

    skills_filtered = await client.get(f"/api/v1/skills?category_id={new_cat_id}")
    assert skills_filtered.status_code == 200
    assert len(skills_filtered.json()) == 1
    assert skills_filtered.json()[0]["name"] == "Penetration Testing"

    patch_res = await client.patch(
        f"/api/v1/admin/skills/{new_skill_id}",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"is_active": False},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["is_active"] is False

    skills_pub_after = await client.get(f"/api/v1/skills?category_id={new_cat_id}")
    assert skills_pub_after.json() == []

    admin_skills = await client.get(
        "/api/v1/admin/skills?include_inactive=true",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert admin_skills.status_code == 200
    assert any(s["id"] == new_skill_id and s["is_active"] is False for s in admin_skills.json())


@pytest.mark.asyncio
async def test_discovery_filters_matching_blocks_suspension_and_privacy(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    refs = await _setup_catalog_and_colleges(db_session_factory)
    c_iitm = str(refs["c_iitm_id"])
    c_nitt = str(refs["c_nitt_id"])
    s_py = str(refs["s_py_id"])
    s_ml = str(refs["s_ml_id"])
    s_quant = str(refs["s_quant_id"])

    viewer_token, _ = await _register_student(
        client,
        full_name="Aarav Learner",
        username="aarav_l",
        email="aarav.private@iitm.ac.in",
    )
    await _complete_profile_and_skills(
        client,
        viewer_token,
        profile_payload={
            "full_name": "Aarav Learner",
            "college_id": c_iitm,
            "degree": "B.Tech",
            "branch": "CSE",
            "current_academic_year": 2,
            "graduation_year": 2028,
            "city": "Chennai",
            "state": "Tamil Nadu",
            "preferred_language": "English",
            "preferred_learning_format": "one_on_one",
            "weekly_availability_hours": 6,
            "profile_visibility": "public",
        },
        skills=[
            {"skill_id": s_ml, "direction": "learn", "proficiency": "beginner"},
            {"skill_id": s_py, "direction": "teach", "proficiency": "advanced"},
        ],
    )

    mentor_a_token, mentor_a_id = await _register_student(
        client,
        full_name="Diya Mentor",
        username="diya_m",
        email="diya.secret@iitm.ac.in",
    )
    await _complete_profile_and_skills(
        client,
        mentor_a_token,
        profile_payload={
            "full_name": "Diya Mentor",
            "college_id": c_iitm,
            "degree": "M.Tech",
            "branch": "Data Science",
            "current_academic_year": 1,
            "graduation_year": 2027,
            "city": "Chennai",
            "state": "Tamil Nadu",
            "preferred_language": "English",
            "preferred_learning_format": "one_on_one",
            "weekly_availability_hours": 8,
            "profile_visibility": "public",
        },
        skills=[
            {"skill_id": s_ml, "direction": "teach", "proficiency": "advanced"},
            {"skill_id": s_py, "direction": "learn", "proficiency": "intermediate"},
        ],
    )

    mentor_b_token, mentor_b_id = await _register_student(
        client,
        full_name="Rohan Peer",
        username="rohan_p",
        email="rohan.secret@nitk.edu.in",
    )
    await _complete_profile_and_skills(
        client,
        mentor_b_token,
        profile_payload={
            "full_name": "Rohan Peer",
            "college_id": c_nitt,
            "degree": "B.Tech",
            "branch": "IT",
            "current_academic_year": 3,
            "graduation_year": 2027,
            "city": "Mangaluru",
            "state": "Karnataka",
            "preferred_language": "Kannada",
            "preferred_learning_format": "project_based",
            "weekly_availability_hours": 2,
            "profile_visibility": "public",
        },
        skills=[
            {"skill_id": s_ml, "direction": "teach", "proficiency": "beginner"},
            {"skill_id": s_quant, "direction": "teach", "proficiency": "intermediate"},
        ],
    )

    campus_token, _ = await _register_student(
        client,
        full_name="Campus Hidden",
        username="campus_nitt",
        email="campus@nitk.edu.in",
    )
    await _complete_profile_and_skills(
        client,
        campus_token,
        profile_payload={
            "full_name": "Campus Hidden",
            "college_id": c_nitt,
            "city": "Mangaluru",
            "state": "Karnataka",
            "profile_visibility": "campus_only",
        },
        skills=[{"skill_id": s_ml, "direction": "teach", "proficiency": "advanced"}],
    )

    private_token, _ = await _register_student(
        client,
        full_name="Private User",
        username="priv_user",
        email="priv@example.com",
    )
    await _complete_profile_and_skills(
        client,
        private_token,
        profile_payload={
            "full_name": "Private User",
            "college_id": c_iitm,
            "profile_visibility": "private",
        },
        skills=[{"skill_id": s_ml, "direction": "teach", "proficiency": "advanced"}],
    )

    suspended_token, suspended_id = await _register_student(
        client,
        full_name="Suspended User",
        username="susp_user",
        email="susp@example.com",
    )
    await _complete_profile_and_skills(
        client,
        suspended_token,
        profile_payload={
            "full_name": "Suspended User",
            "college_id": c_iitm,
            "profile_visibility": "public",
        },
        skills=[{"skill_id": s_ml, "direction": "teach", "proficiency": "advanced"}],
    )

    async with db_session_factory() as db:
        susp = (
            await db.execute(select(User).where(User.id == uuid.UUID(suspended_id)))
        ).scalar_one()
        susp.is_suspended = True

        diya = (
            await db.execute(select(User).where(User.id == uuid.UUID(mentor_a_id)))
        ).scalar_one()
        diya.last_active_at = datetime.now(UTC) - timedelta(hours=2)

        sess = SkillSession(
            mentor_id=uuid.UUID(mentor_a_id),
            learner_id=uuid.UUID(mentor_b_id),
            skill_id=uuid.UUID(s_ml),
            status="completed",
            completed_at=datetime.now(UTC) - timedelta(days=1),
        )
        db.add(sess)
        await db.flush()
        db.add(
            SessionReview(
                session_id=sess.id,
                reviewer_id=uuid.UUID(mentor_b_id),
                reviewee_id=uuid.UUID(mentor_a_id),
                rating=5,
                comment="Excellent ML explanation!",
            )
        )
        await db.commit()

    # 1. Compatible matches sorted by explainable score
    matches_res = await client.get(
        "/api/v1/discover/students?mode=matches",
        headers={"Authorization": f"Bearer {viewer_token}"},
    )
    assert matches_res.status_code == 200, matches_res.text
    payload = matches_res.json()
    usernames = [item["username"] for item in payload["items"]]
    assert usernames == ["diya_m", "rohan_p"]
    assert "aarav_l" not in usernames
    assert "priv_user" not in usernames
    assert "susp_user" not in usernames
    assert "campus_nitt" not in usernames

    diya_card = payload["items"][0]
    rohan_card = payload["items"][1]
    assert diya_card["match_score"] > rohan_card["match_score"]
    assert diya_card["completed_sessions_count"] == 1
    assert diya_card["average_rating"] == 5.0
    assert diya_card["reviews_count"] == 1
    assert any("Machine Learning" in r for r in diya_card["match_reasons"])
    assert any("Mutual skill swap" in r for r in diya_card["match_reasons"])

    for item in payload["items"]:
        assert "email" not in item

    # 2. Search & filters: skill, college, location (state/city), proficiency, format
    by_skill = await client.get(f"/api/v1/discover/students?skill_id={s_quant}")
    assert by_skill.status_code == 200
    assert [i["username"] for i in by_skill.json()["items"]] == ["rohan_p"]

    by_college = await client.get(f"/api/v1/discover/students?college_id={c_iitm}")
    assert {i["username"] for i in by_college.json()["items"]} == {"diya_m", "aarav_l"}

    by_location = await client.get("/api/v1/discover/students?state=Karnataka&city=Mangaluru")
    assert [i["username"] for i in by_location.json()["items"]] == ["rohan_p"]

    by_proficiency = await client.get(
        f"/api/v1/discover/students?skill_id={s_ml}&proficiency=advanced"
    )
    assert [i["username"] for i in by_proficiency.json()["items"]] == ["diya_m"]

    by_format = await client.get("/api/v1/discover/students?learning_format=project_based")
    assert [i["username"] for i in by_format.json()["items"]] == ["rohan_p"]

    paged = await client.get("/api/v1/discover/students?page=1&page_size=2")
    assert paged.status_code == 200
    assert paged.json()["total"] == 3
    assert len(paged.json()["items"]) == 2
    assert paged.json()["total_pages"] == 2

    # 3. Blocking excludes user bidirectionally
    block_res = await client.post(
        f"/api/v1/users/{mentor_a_id}/block",
        headers={"Authorization": f"Bearer {viewer_token}"},
    )
    assert block_res.status_code == 201

    blocks_list = await client.get(
        "/api/v1/users/me/blocks",
        headers={"Authorization": f"Bearer {viewer_token}"},
    )
    assert blocks_list.status_code == 200
    assert [b["username"] for b in blocks_list.json()] == ["diya_m"]

    after_block_viewer = await client.get(
        "/api/v1/discover/students?mode=matches",
        headers={"Authorization": f"Bearer {viewer_token}"},
    )
    assert [i["username"] for i in after_block_viewer.json()["items"]] == ["rohan_p"]

    after_block_diya = await client.get(
        "/api/v1/discover/students",
        headers={"Authorization": f"Bearer {mentor_a_token}"},
    )
    assert "aarav_l" not in [i["username"] for i in after_block_diya.json()["items"]]

    profile_blocked = await client.get(
        "/api/v1/profiles/aarav_l",
        headers={"Authorization": f"Bearer {mentor_a_token}"},
    )
    assert profile_blocked.status_code == 404

    unblock_res = await client.delete(
        f"/api/v1/users/{mentor_a_id}/block",
        headers={"Authorization": f"Bearer {viewer_token}"},
    )
    assert unblock_res.status_code == 200
    after_unblock = await client.get(
        "/api/v1/discover/students?mode=matches",
        headers={"Authorization": f"Bearer {viewer_token}"},
    )
    assert [i["username"] for i in after_unblock.json()["items"]] == ["diya_m", "rohan_p"]
