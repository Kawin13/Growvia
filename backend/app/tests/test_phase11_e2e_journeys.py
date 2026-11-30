"""Phase 11 End-to-End Real-World Student Journeys & Production Config Guard Tests."""
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.models.college import College
from app.models.skill import Skill, SkillCategory
from app.models.user import User, UserRole


async def _register(
    client: AsyncClient, name: str, username: str, email: str
) -> tuple[str, str]:
    res = await client.post(
        "/api/v1/auth/register",
        json={
            "full_name": name,
            "username": username,
            "email": email,
            "password": "GrowviaPass#2026!",
        },
    )
    assert res.status_code == 201, res.text
    return res.json()["access_token"], res.json()["user"]["id"]


@pytest.mark.asyncio
async def test_complete_end_to_end_real_world_student_journey(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Tests steps 1-11: onboarding, discovery, request, session, settle, review & portfolio."""
    async with db_session_factory() as db:
        col_a = College(
            name="IIT Madras",
            short_name="IITM",
            city="Chennai",
            state="Tamil Nadu",
            institution_type="engineering",
            verification_status="verified",
        )
        col_b = College(
            name="NIT Surathkal",
            short_name="NITK",
            city="Mangaluru",
            state="Karnataka",
            institution_type="engineering",
            verification_status="verified",
        )
        cat = SkillCategory(slug="e2e-prog", name="Programming", display_order=1)
        db.add_all([col_a, col_b, cat])
        await db.flush()
        sk_fastapi = Skill(
            slug="e2e-fastapi", name="FastAPI", category=cat.slug, category_id=cat.id
        )
        sk_sql = Skill(slug="e2e-sql", name="PostgreSQL", category=cat.slug, category_id=cat.id)
        db.add_all([sk_fastapi, sk_sql])
        await db.commit()
        col_a_id, col_b_id = str(col_a.id), str(col_b.id)
        sk_fastapi_id, sk_sql_id = str(sk_fastapi.id), str(sk_sql.id)

    # 1 & 2. Student A and Student B register from different Indian colleges
    a_tok, a_id = await _register(client, "Aarav IITM", "aarav_e2e", "aarav.e2e@iitm.ac.in")
    b_tok, b_id = await _register(client, "Diya NITK", "diya_e2e", "diya.e2e@nitk.edu.in")

    # 3. Both complete onboarding & skill configuration
    upd_a = await client.patch(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {a_tok}"},
        json={
            "college_id": col_a_id,
            "degree": "B.Tech",
            "branch": "CSE",
            "current_academic_year": 3,
            "graduation_year": 2027,
            "weekly_availability_hours": 6,
            "preferred_learning_format": "one_on_one",
            "onboarding_completed": True,
        },
    )
    assert upd_a.status_code == 200
    sk_a = await client.put(
        "/api/v1/users/me/skills",
        headers={"Authorization": f"Bearer {a_tok}"},
        json={
            "skills": [
                {"skill_id": sk_sql_id, "direction": "teach", "proficiency": "intermediate"},
                {"skill_id": sk_fastapi_id, "direction": "learn", "proficiency": "beginner"},
            ]
        },
    )
    assert sk_a.status_code == 200

    upd_b = await client.patch(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {b_tok}"},
        json={
            "college_id": col_b_id,
            "degree": "B.Tech",
            "branch": "IT",
            "current_academic_year": 4,
            "graduation_year": 2026,
            "weekly_availability_hours": 6,
            "preferred_learning_format": "one_on_one",
            "onboarding_completed": True,
        },
    )
    assert upd_b.status_code == 200
    sk_b = await client.put(
        "/api/v1/users/me/skills",
        headers={"Authorization": f"Bearer {b_tok}"},
        json={
            "skills": [
                {"skill_id": sk_fastapi_id, "direction": "teach", "proficiency": "advanced"},
                {"skill_id": sk_sql_id, "direction": "learn", "proficiency": "intermediate"},
            ]
        },
    )
    assert sk_b.status_code == 200

    # 4. Student A discovers Student B via rule-based matching without exposing email
    disc = await client.get(
        "/api/v1/discover/students?mode=matches",
        headers={"Authorization": f"Bearer {a_tok}"},
    )
    assert disc.status_code == 200
    items = disc.json()["items"]
    assert len(items) == 1
    assert items[0]["username"] == "diya_e2e"
    assert items[0]["college_name"] == "NIT Surathkal"
    assert "email" not in items[0]
    assert len(items[0]["match_reasons"]) >= 1

    # 5. Student A sends a learning request to Student B
    lr_res = await client.post(
        "/api/v1/learning-requests",
        headers={"Authorization": f"Bearer {a_tok}"},
        json={
            "mentor_id": b_id,
            "skill_id": sk_fastapi_id,
            "title": "FastAPI Dependency Injection Mentoring",
            "description": "Need walkthrough of async dependencies and RBAC.",
            "preferred_format": "one_on_one",
        },
    )
    assert lr_res.status_code == 201, lr_res.text
    lr_id = lr_res.json()["id"]

    # 6 & 7. Student B accepts (places 10-credit hold -> A has 0 available) & schedules session
    acc_res = await client.post(
        f"/api/v1/learning-requests/{lr_id}/accept",
        headers={"Authorization": f"Bearer {b_tok}"},
    )
    assert acc_res.status_code == 200

    # Insufficient credits check: A now has 0 available (10 held), so requesting SQL fails with 400
    insuff_res = await client.post(
        "/api/v1/learning-requests",
        headers={"Authorization": f"Bearer {a_tok}"},
        json={
            "mentor_id": b_id,
            "skill_id": sk_sql_id,
            "title": "Second Request Without Credits",
            "description": "Should fail due to insufficient available balance.",
            "preferred_format": "one_on_one",
        },
    )
    assert insuff_res.status_code == 400

    sched_res = await client.post(
        f"/api/v1/learning-requests/{lr_id}/schedule",
        headers={"Authorization": f"Bearer {b_tok}"},
        json={
            "scheduled_start": (datetime.now(UTC) + timedelta(hours=2)).isoformat(),
            "session_duration_minutes": 45,
            "meeting_link": "https://meet.google.com/growvia-e2e",
        },
    )
    assert sched_res.status_code == 200
    session_id = sched_res.json()["skill_session_id"]
    assert session_id is not None

    # 8. Both attend and independently confirm completion
    c1 = await client.post(
        f"/api/v1/learning-requests/{lr_id}/confirm-completion",
        headers={"Authorization": f"Bearer {a_tok}"},
    )
    assert c1.status_code == 200
    assert c1.json()["status"] == "scheduled"

    c2 = await client.post(
        f"/api/v1/learning-requests/{lr_id}/confirm-completion",
        headers={"Authorization": f"Bearer {b_tok}"},
    )
    assert c2.status_code == 200
    assert c2.json()["status"] == "completed"

    # 9. Verify atomic credit settlement
    wal_a = (
        await client.get("/api/v1/wallet/me", headers={"Authorization": f"Bearer {a_tok}"})
    ).json()
    wal_b = (
        await client.get("/api/v1/wallet/me", headers={"Authorization": f"Bearer {b_tok}"})
    ).json()
    assert wal_a["available_balance"] == 0
    assert wal_a["held_balance"] == 0
    assert wal_a["total_spent"] == 10
    assert wal_b["available_balance"] == 20
    assert wal_b["held_balance"] == 0
    assert wal_b["total_earned"] == 10

    # 10. Both participants review the completed session
    rev_a = await client.post(
        f"/api/v1/reputation/sessions/{session_id}/reviews",
        headers={"Authorization": f"Bearer {a_tok}"},
        json={
            "rating": 5,
            "teaching_quality": 5,
            "communication": 5,
            "reliability": 5,
            "comment": "Clear architecture walkthrough!",
        },
    )
    rev_b = await client.post(
        f"/api/v1/reputation/sessions/{session_id}/reviews",
        headers={"Authorization": f"Bearer {b_tok}"},
        json={
            "rating": 5,
            "teaching_quality": 4,
            "communication": 5,
            "reliability": 5,
            "comment": "Engaged learner!",
        },
    )
    assert rev_a.status_code == 201
    assert rev_b.status_code == 201

    # 11. Both see updated public portfolios, verified contributions & earned badges
    port_b = (
        await client.get(
            "/api/v1/portfolio/diya_e2e",
            headers={"Authorization": f"Bearer {a_tok}"},
        )
    ).json()
    assert port_b["reputation"]["teaching_contributions_count"] == 1
    assert port_b["reputation"]["reviews_count"] == 1
    assert port_b["reputation"]["average_overall_rating"] == 5.0
    assert "first-contributor" in {
        b["badge"]["slug"] for b in port_b["reputation"]["badges"]
    }
    assert len(port_b["verified_contributions"]) == 1

    port_a = (
        await client.get(
            "/api/v1/portfolio/aarav_e2e",
            headers={"Authorization": f"Bearer {b_tok}"},
        )
    ).json()
    assert port_a["reputation"]["learning_sessions_count"] == 1
    assert port_a["reputation"]["reviews_count"] == 1


@pytest.mark.asyncio
async def test_cancellation_dispute_suspension_and_production_config_guards(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    admin_tok, admin_id = await _register(
        client, "Prod Admin", "prod_admin_11", "prodadmin11@growvia.in"
    )
    l_tok, l_id = await _register(client, "Learner E2E", "lrn_11", "lrn11@vit.ac.in")
    m_tok, m_id = await _register(client, "Mentor E2E", "mnt_11", "mnt11@vit.ac.in")

    async with db_session_factory() as db:
        adm = await db.get(User, uuid.UUID(admin_id))
        assert adm is not None
        adm.role = UserRole.ADMIN.value
        cat = SkillCategory(slug="e2e-edge", name="Edge", display_order=2)
        db.add(cat)
        await db.flush()
        sk = Skill(slug="e2e-git", name="Git", category=cat.slug, category_id=cat.id)
        db.add(sk)
        await db.commit()
        sk_id = str(sk.id)

    # 1. Request -> cancel releases hold back to 10
    lr1 = (
        await client.post(
            "/api/v1/learning-requests",
            headers={"Authorization": f"Bearer {l_tok}"},
            json={
                "mentor_id": m_id,
                "skill_id": sk_id,
                "title": "Git Rebase Help",
                "description": "Resolve merge conflicts cleanly.",
                "preferred_format": "one_on_one",
            },
        )
    ).json()["id"]
    can_res = await client.post(
        f"/api/v1/learning-requests/{lr1}/cancel",
        headers={"Authorization": f"Bearer {l_tok}"},
        json={"reason": "Schedule changed cleanly."},
    )
    assert can_res.status_code == 200
    assert (
        await client.get("/api/v1/wallet/me", headers={"Authorization": f"Bearer {l_tok}"})
    ).json()["available_balance"] == 10

    # 2. Dispute freezes credits -> Admin resolves refund_learner
    sess_res = await client.post(
        "/api/v1/learning-sessions",
        headers={"Authorization": f"Bearer {l_tok}"},
        json={
            "mentor_id": m_id,
            "skill_id": sk_id,
            "title": "Git Bisect Session",
            "agenda": "Debug regression commit.",
            "scheduled_start": (datetime.now(UTC) + timedelta(hours=3)).isoformat(),
            "duration_minutes": 30,
            "session_format": "online",
        },
    )
    assert sess_res.status_code == 201
    sid = sess_res.json()["id"]
    await client.post(
        f"/api/v1/learning-sessions/{sid}/confirm-availability",
        headers={"Authorization": f"Bearer {m_tok}"},
    )
    await client.post(
        f"/api/v1/learning-sessions/{sid}/dispute",
        headers={"Authorization": f"Bearer {l_tok}"},
        json={"reason": "Mentor could not attend scheduled slot."},
    )
    disputes = (
        await client.get(
            "/api/v1/admin/disputes?status=open",
            headers={"Authorization": f"Bearer {admin_tok}"},
        )
    ).json()
    assert len(disputes) == 1
    res_d = await client.post(
        f"/api/v1/admin/disputes/{disputes[0]['id']}/resolve",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={
            "outcome": "refund_learner",
            "resolution_note": "Verified mentor absence; refunded held credits.",
        },
    )
    assert res_d.status_code == 200
    assert (
        await client.get("/api/v1/wallet/me", headers={"Authorization": f"Bearer {l_tok}"})
    ).json()["available_balance"] == 10

    # 3. Account suspension blocks user actions
    susp = await client.post(
        f"/api/v1/admin/users/{m_id}/suspend",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"reason": "Missed verified scheduled sessions repeatedly."},
    )
    assert susp.status_code == 200
    blocked_req = await client.post(
        "/api/v1/learning-requests",
        headers={"Authorization": f"Bearer {m_tok}"},
        json={
            "mentor_id": l_id,
            "skill_id": sk_id,
            "title": "Should Be Blocked",
            "description": "Suspended accounts cannot create requests.",
            "preferred_format": "one_on_one",
        },
    )
    assert blocked_req.status_code == 403

    # 4. Production settings reject insecure dev secrets, debug=true, or insecure cookies
    with pytest.raises(ValidationError):
        Settings(
            APP_ENV="production",
            APP_DEBUG=True,
            JWT_SECRET_KEY="x" * 64,
            REFRESH_COOKIE_SECURE=True,
        )
    with pytest.raises(ValidationError):
        Settings(
            APP_ENV="production",
            APP_DEBUG=False,
            JWT_SECRET_KEY="dev-only-insecure-secret",
            REFRESH_COOKIE_SECURE=True,
        )
    with pytest.raises(ValidationError):
        Settings(
            APP_ENV="production",
            APP_DEBUG=False,
            JWT_SECRET_KEY="z" * 64,
            REFRESH_COOKIE_SECURE=False,
        )
