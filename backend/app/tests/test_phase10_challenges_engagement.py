"""Phase 10 tests: skill challenges, ledger rewards, daily dashboard & notification prefs."""
import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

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
async def test_challenge_lifecycle_objective_subjective_and_no_credits_on_view(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    admin_tok, admin_id = await _register(
        client, "Challenge Admin", "ch_admin_p10", "chadmin.p10@growvia.in"
    )
    st_a_tok, _ = await _register(
        client, "Student A", "sta_p10", "sta.p10@vit.ac.in"
    )
    st_b_tok, _ = await _register(
        client, "Student B", "stb_p10", "stb.p10@vit.ac.in"
    )

    async with db_session_factory() as db:
        adm = await db.get(User, uuid.UUID(admin_id))
        assert adm is not None
        adm.role = UserRole.ADMIN.value
        await db.commit()

    # Students cannot create challenges
    forbid_create = await client.post(
        "/api/v1/admin/challenges",
        headers={"Authorization": f"Bearer {st_a_tok}"},
        json={
            "title": "Unauthorized Challenge",
            "category": "programming",
            "difficulty": "beginner",
            "instructions": "Print hello world in Python.",
            "evaluation_type": "objective",
            "objective_answer": "print('hello')",
            "credit_reward": 5,
            "status": "published",
        },
    )
    assert forbid_create.status_code == 403

    # Admin creates objective SQL challenge, subjective UI/UX challenge, and a draft challenge
    obj_res = await client.post(
        "/api/v1/admin/challenges",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={
            "title": "SQL Count Users Query",
            "category": "sql",
            "difficulty": "beginner",
            "instructions": "Write a standard SQL statement to count all rows in table users.",
            "evaluation_type": "objective",
            "objective_answer": "SELECT COUNT(*) FROM users",
            "credit_reward": 5,
            "status": "published",
        },
    )
    assert obj_res.status_code == 201, obj_res.text
    obj_id = obj_res.json()["id"]

    subj_res = await client.post(
        "/api/v1/admin/challenges",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={
            "title": "Mobile Onboarding Wireframe Critique",
            "category": "ui_ux",
            "difficulty": "intermediate",
            "instructions": (
                "Suggest 3 accessibility improvements for a dense student onboarding form."
            ),
            "evaluation_type": "subjective",
            "credit_reward": 8,
            "status": "published",
        },
    )
    assert subj_res.status_code == 201
    subj_id = subj_res.json()["id"]

    draft_res = await client.post(
        "/api/v1/admin/challenges",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={
            "title": "Unpublished Draft Aptitude",
            "category": "aptitude",
            "difficulty": "beginner",
            "instructions": "Draft problem not visible to students yet.",
            "evaluation_type": "objective",
            "objective_answer": "42",
            "credit_reward": 5,
            "status": "draft",
        },
    )
    assert draft_res.status_code == 201

    # Student browse excludes draft & NEVER leaks objective_answer; viewing never awards credits
    list_res = await client.get(
        "/api/v1/challenges",
        headers={"Authorization": f"Bearer {st_a_tok}"},
    )
    assert list_res.status_code == 200
    assert len(list_res.json()) == 2
    assert all("objective_answer" not in item for item in list_res.json())

    view_res = await client.get(
        f"/api/v1/challenges/{obj_id}",
        headers={"Authorization": f"Bearer {st_a_tok}"},
    )
    assert view_res.status_code == 200
    assert "objective_answer" not in view_res.json()

    wal_after_view = await client.get(
        "/api/v1/wallet/me",
        headers={"Authorization": f"Bearer {st_a_tok}"},
    )
    assert wal_after_view.json()["available_balance"] == 10

    # Wrong objective attempt earns 0 credits; duplicate blocked
    wrong_sub = await client.post(
        f"/api/v1/challenges/{obj_id}/submit",
        headers={"Authorization": f"Bearer {st_a_tok}"},
        json={"answer_text": "SELECT * FROM users"},
    )
    assert wrong_sub.status_code == 201
    assert wrong_sub.json()["status"] == "needs_revision"
    assert wrong_sub.json()["credits_awarded"] == 0
    assert (
        await client.get(
            "/api/v1/wallet/me", headers={"Authorization": f"Bearer {st_a_tok}"}
        )
    ).json()["available_balance"] == 10

    dup_sub = await client.post(
        f"/api/v1/challenges/{obj_id}/submit",
        headers={"Authorization": f"Bearer {st_a_tok}"},
        json={"answer_text": "SELECT COUNT(*) FROM users"},
    )
    assert dup_sub.status_code == 409

    # Correct objective answer by Student B awards 5 credits via wallet ledger
    good_sub = await client.post(
        f"/api/v1/challenges/{obj_id}/submit",
        headers={"Authorization": f"Bearer {st_b_tok}"},
        json={"answer_text": "  select   count(*)  from  users "},
    )
    assert good_sub.status_code == 201
    assert good_sub.json()["status"] == "passed"
    assert good_sub.json()["score"] == 100
    assert good_sub.json()["credits_awarded"] == 5
    assert good_sub.json()["ledger_transaction_id"] is not None

    wal_b_1 = (
        await client.get("/api/v1/wallet/me", headers={"Authorization": f"Bearer {st_b_tok}"})
    ).json()
    assert wal_b_1["available_balance"] == 15

    # Subjective submission goes to pending_review (0 credits until reviewer evaluates)
    subj_sub = await client.post(
        f"/api/v1/challenges/{subj_id}/submit",
        headers={"Authorization": f"Bearer {st_b_tok}"},
        json={
            "answer_text": "Add explicit labels, inline validation errors, and 4.5:1 contrast.",
            "attachment_url": "https://figma.com/file/sample-critique",
        },
    )
    assert subj_sub.status_code == 201
    assert subj_sub.json()["status"] == "pending_review"
    assert subj_sub.json()["credits_awarded"] == 0
    sub_id = subj_sub.json()["id"]

    # Student cannot review subjective submissions
    forbid_rev = await client.post(
        f"/api/v1/admin/challenges/submissions/{sub_id}/review",
        headers={"Authorization": f"Bearer {st_b_tok}"},
        json={"status": "passed", "score": 100, "feedback": "Self pass"},
    )
    assert forbid_rev.status_code == 403

    # Admin reviews -> awards 8 credits -> cannot double award
    pend_list = await client.get(
        "/api/v1/admin/challenges/submissions/pending",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert pend_list.status_code == 200
    assert len(pend_list.json()) == 1

    rev_res = await client.post(
        f"/api/v1/admin/challenges/submissions/{sub_id}/review",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={
            "status": "passed",
            "score": 92,
            "feedback": "Thoughtful WCAG contrast & label suggestions.",
        },
    )
    assert rev_res.status_code == 200
    assert rev_res.json()["credits_awarded"] == 8

    wal_b_2 = (
        await client.get("/api/v1/wallet/me", headers={"Authorization": f"Bearer {st_b_tok}"})
    ).json()
    assert wal_b_2["available_balance"] == 23

    double_rev = await client.post(
        f"/api/v1/admin/challenges/submissions/{sub_id}/review",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"status": "passed", "score": 100, "feedback": "Double award attempt"},
    )
    assert double_rev.status_code == 409


@pytest.mark.asyncio
async def test_daily_dashboard_and_notification_preferences_safeguards(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    admin_tok, admin_id = await _register(
        client, "Dash Admin", "d_admin_p10", "dadmin.p10@growvia.in"
    )
    st_tok, _ = await _register(
        client, "Rohan Daily", "rohan_p10", "rohan.p10@iitb.ac.in"
    )

    async with db_session_factory() as db:
        adm = await db.get(User, uuid.UUID(admin_id))
        assert adm is not None
        adm.role = UserRole.ADMIN.value
        await db.commit()

    ch = await client.post(
        "/api/v1/admin/challenges",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={
            "title": "Python List Comprehension",
            "category": "programming",
            "difficulty": "beginner",
            "instructions": "Evaluate [x*x for x in range(3)].",
            "evaluation_type": "objective",
            "objective_answer": "[0, 1, 4]",
            "credit_reward": 5,
            "status": "published",
        },
    )
    assert ch.status_code == 201
    ch_id = ch.json()["id"]

    # Default notification preferences: email disabled when SMTP not configured
    prefs_res = await client.get(
        "/api/v1/notifications/preferences",
        headers={"Authorization": f"Bearer {st_tok}"},
    )
    assert prefs_res.status_code == 200
    assert prefs_res.json()["email_provider_configured"] is False
    assert prefs_res.json()["email_notifications_enabled"] is False

    # Enabling email notifications without configured SMTP provider is rejected cleanly
    bad_email_pref = await client.put(
        "/api/v1/notifications/preferences",
        headers={"Authorization": f"Bearer {st_tok}"},
        json={"email_notifications_enabled": True},
    )
    assert bad_email_pref.status_code == 400

    # Disable in_app_challenges preference cleanly
    upd_pref = await client.put(
        "/api/v1/notifications/preferences",
        headers={"Authorization": f"Bearer {st_tok}"},
        json={"in_app_challenges": False},
    )
    assert upd_pref.status_code == 200
    assert upd_pref.json()["in_app_challenges"] is False

    # Pass challenge and verify /dashboard/daily reflects real DB state
    sub = await client.post(
        f"/api/v1/challenges/{ch_id}/submit",
        headers={"Authorization": f"Bearer {st_tok}"},
        json={"answer_text": "[0, 1, 4]"},
    )
    assert sub.status_code == 201
    assert sub.json()["credits_awarded"] == 5

    dash = await client.get(
        "/api/v1/dashboard/daily",
        headers={"Authorization": f"Bearer {st_tok}"},
    )
    assert dash.status_code == 200, dash.text
    d = dash.json()
    assert d["credit_balance"] == 15
    assert len(d["available_challenges"]) == 1
    assert any(a["kind"] == "challenge" for a in d["recent_activity"])
    assert any(a["kind"] == "credit" for a in d["recent_activity"])
