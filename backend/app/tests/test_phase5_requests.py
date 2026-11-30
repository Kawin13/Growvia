"""Phase 5 workflow tests: Quick Help, Learning Requests, Credits, Audits & Notifications."""
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.safety import SkillSession
from app.models.skill import Skill, SkillCategory
from app.models.user import User


async def _register(client: AsyncClient, name: str, username: str, email: str) -> tuple[str, str]:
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


async def _seed_skill(db_session_factory: async_sessionmaker[AsyncSession]) -> str:
    async with db_session_factory() as db:
        cat = SkillCategory(slug="programming", name="Programming", display_order=1)
        db.add(cat)
        await db.flush()
        skill = Skill(slug="java", name="Java", category=cat.slug, category_id=cat.id)
        db.add(skill)
        await db.commit()
        return str(skill.id)


@pytest.mark.asyncio
async def test_quick_help_lifecycle_interest_accept_reject_report_and_expiry(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    skill_id = await _seed_skill(db_session_factory)
    author_tok, _ = await _register(client, "Meera Student", "meera_q", "meera@college.edu.in")
    helper_a_tok, helper_a_id = await _register(
        client, "Vikram Mentor", "vikram_h", "vikram@college.edu.in"
    )
    helper_b_tok, _ = await _register(client, "Neha Peer", "neha_h", "neha@college.edu.in")

    expires = (datetime.now(UTC) + timedelta(days=3)).isoformat()
    pref_date = (datetime.now(UTC) + timedelta(days=1)).isoformat()

    # 1. Publish Quick Help request
    create_res = await client.post(
        "/api/v1/quick-help",
        headers={"Authorization": f"Bearer {author_tok}"},
        json={
            "title": "I need help understanding Java inheritance.",
            "description": "Struggling with super(), method overriding, and polymorphism.",
            "skill_id": skill_id,
            "difficulty_level": "beginner",
            "preferred_format": "one_on_one",
            "preferred_date": pref_date,
            "availability_notes": "Weekdays after 6 PM IST",
            "attachment_url": "https://gist.github.com/example/java-inheritance",
            "expires_at": expires,
            "credit_cost": 1,
        },
    )
    assert create_res.status_code == 201, create_res.text
    qh_id = create_res.json()["id"]

    # Duplicate active Quick Help prevented
    dup_res = await client.post(
        "/api/v1/quick-help",
        headers={"Authorization": f"Bearer {author_tok}"},
        json={
            "title": "  I need help understanding Java inheritance. ",
            "description": "Same problem posted again should fail.",
            "skill_id": skill_id,
            "difficulty_level": "beginner",
            "preferred_format": "one_on_one",
            "expires_at": expires,
        },
    )
    assert dup_res.status_code == 409

    # Non-owner edit blocked, owner edit succeeds
    forbidden_edit = await client.patch(
        f"/api/v1/quick-help/{qh_id}",
        headers={"Authorization": f"Bearer {helper_a_tok}"},
        json={"title": "Hacked title"},
    )
    assert forbidden_edit.status_code == 403

    edit_res = await client.patch(
        f"/api/v1/quick-help/{qh_id}",
        headers={"Authorization": f"Bearer {author_tok}"},
        json={"availability_notes": "Weekdays 7 PM - 9 PM IST"},
    )
    assert edit_res.status_code == 200
    assert edit_res.json()["availability_notes"] == "Weekdays 7 PM - 9 PM IST"

    # Author cannot express interest on own request
    self_int = await client.post(
        f"/api/v1/quick-help/{qh_id}/interest",
        headers={"Authorization": f"Bearer {author_tok}"},
        json={"message": "Helping myself"},
    )
    assert self_int.status_code == 403

    # Helpers browse and express interest
    browse_res = await client.get(
        f"/api/v1/quick-help?scope=others&skill_id={skill_id}",
        headers={"Authorization": f"Bearer {helper_a_tok}"},
    )
    assert browse_res.status_code == 200
    assert browse_res.json()["total"] == 1

    int_a = await client.post(
        f"/api/v1/quick-help/{qh_id}/interest",
        headers={"Authorization": f"Bearer {helper_a_tok}"},
        json={"message": "I can explain super() and dynamic dispatch with examples."},
    )
    assert int_a.status_code == 201
    int_a_id = int_a.json()["id"]

    int_b = await client.post(
        f"/api/v1/quick-help/{qh_id}/interest",
        headers={"Authorization": f"Bearer {helper_b_tok}"},
        json={"message": "Happy to pair program on OOP."} ,
    )
    assert int_b.status_code == 201
    int_b_id = int_b.json()["id"]

    # Author received interest notifications
    author_notifs = await client.get(
        "/api/v1/notifications",
        headers={"Authorization": f"Bearer {author_tok}"},
    )
    assert author_notifs.status_code == 200
    assert author_notifs.json()["unread_count"] == 2
    assert all(i["event_type"] == "request_received" for i in author_notifs.json()["items"])

    # Helper B cannot accept interests
    forbid_resp = await client.post(
        f"/api/v1/quick-help/{qh_id}/interests/{int_a_id}/respond",
        headers={"Authorization": f"Bearer {helper_b_tok}"},
        json={"action": "accept"},
    )
    assert forbid_resp.status_code == 403

    # Author rejects Helper B and accepts Helper A
    rej_res = await client.post(
        f"/api/v1/quick-help/{qh_id}/interests/{int_b_id}/respond",
        headers={"Authorization": f"Bearer {author_tok}"},
        json={"action": "reject"},
    )
    assert rej_res.status_code == 200

    acc_res = await client.post(
        f"/api/v1/quick-help/{qh_id}/interests/{int_a_id}/respond",
        headers={"Authorization": f"Bearer {author_tok}"},
        json={"action": "accept"},
    )
    assert acc_res.status_code == 200
    assert acc_res.json()["status"] == "in_progress"
    assert acc_res.json()["accepted_helper_id"] == helper_a_id

    # Helper A received accepted notification
    helper_a_notifs = await client.get(
        "/api/v1/notifications",
        headers={"Authorization": f"Bearer {helper_a_tok}"},
    )
    assert any(i["event_type"] == "request_accepted" for i in helper_a_notifs.json()["items"])

    # Helper B received rejected notification & cannot view audit log
    helper_b_notifs = await client.get(
        "/api/v1/notifications",
        headers={"Authorization": f"Bearer {helper_b_tok}"},
    )
    assert any(i["event_type"] == "request_rejected" for i in helper_b_notifs.json()["items"])

    audit_forbid = await client.get(
        f"/api/v1/quick-help/{qh_id}/audit",
        headers={"Authorization": f"Bearer {helper_b_tok}"},
    )
    assert audit_forbid.status_code == 403

    audit_ok = await client.get(
        f"/api/v1/quick-help/{qh_id}/audit",
        headers={"Authorization": f"Bearer {author_tok}"},
    )
    assert audit_ok.status_code == 200
    actions = [a["action"] for a in audit_ok.json()]
    assert "created" in actions
    assert "interest_accepted" in actions

    # Report inappropriate content & close request
    report_res = await client.post(
        f"/api/v1/quick-help/{qh_id}/report",
        headers={"Authorization": f"Bearer {helper_b_tok}"},
        json={"reason": "Off-topic attachment", "details": "Suspicious link"},
    )
    assert report_res.status_code == 201

    close_res = await client.post(
        f"/api/v1/quick-help/{qh_id}/close",
        headers={"Authorization": f"Bearer {author_tok}"},
    )
    assert close_res.status_code == 200
    assert close_res.json()["status"] == "closed"

    # Auto-expiry of past Quick Help post when browsed
    short_res = await client.post(
        "/api/v1/quick-help",
        headers={"Authorization": f"Bearer {author_tok}"},
        json={
            "title": "Expiring Java Generics Question",
            "description": "Need help understanding bounded wildcards.",
            "skill_id": skill_id,
            "expires_at": (datetime.now(UTC) + timedelta(minutes=30)).isoformat(),
        },
    )
    short_id = short_res.json()["id"]
    async with db_session_factory() as db:
        from app.models.requests import QuickHelpRequest

        row = (
            await db.execute(
                select(QuickHelpRequest).where(QuickHelpRequest.id == uuid.UUID(short_id))
            )
        ).scalar_one()
        row.expires_at = datetime.now(UTC) - timedelta(minutes=5)
        await db.commit()

    mine_res = await client.get(
        "/api/v1/quick-help?scope=mine&status=all",
        headers={"Authorization": f"Bearer {author_tok}"},
    )
    expired_row = next(i for i in mine_res.json()["items"] if i["id"] == short_id)
    assert expired_row["status"] == "expired"


@pytest.mark.asyncio
async def test_learning_request_workflow_credits_authorization_and_notifications(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    skill_id = await _seed_skill(db_session_factory)
    learner_tok, learner_id = await _register(
        client, "Riya Learner", "riya_lr", "riya@iitm.ac.in"
    )
    mentor_tok, mentor_id = await _register(
        client, "Arjun Mentor", "arjun_m", "arjun@iitm.ac.in"
    )
    outsider_tok, _ = await _register(
        client, "Karan Outsider", "karan_o", "karan@iitm.ac.in"
    )

    # Valid learning request (server policy charges 10 credits from starter 10)
    req_res = await client.post(
        "/api/v1/learning-requests",
        headers={"Authorization": f"Bearer {learner_tok}"},
        json={
            "mentor_id": mentor_id,
            "skill_id": skill_id,
            "title": "Java Inheritance & Interfaces Session",
            "description": "Looking for a 1-on-1 walkthrough of OOP principles.",
            "difficulty_level": "beginner",
            "preferred_format": "one_on_one",
            "credit_cost": 1,  # ignored by server policy (10 credits)
        },
    )
    assert req_res.status_code == 201, req_res.text
    lr_id = req_res.json()["id"]
    assert req_res.json()["status"] == "pending"
    assert req_res.json()["credit_cost"] == 10

    # Duplicate active learning request rejected
    dup_lr = await client.post(
        "/api/v1/learning-requests",
        headers={"Authorization": f"Bearer {learner_tok}"},
        json={
            "mentor_id": mentor_id,
            "skill_id": skill_id,
            "title": "Another Java Session",
            "description": "Duplicate active mentor+skill request.",
        },
    )
    assert dup_lr.status_code == 409

    # Requester cannot accept their own request; outsider cannot accept
    self_accept = await client.post(
        f"/api/v1/learning-requests/{lr_id}/accept",
        headers={"Authorization": f"Bearer {learner_tok}"},
    )
    assert self_accept.status_code == 403

    outsider_accept = await client.post(
        f"/api/v1/learning-requests/{lr_id}/accept",
        headers={"Authorization": f"Bearer {outsider_tok}"},
    )
    assert outsider_accept.status_code == 403

    # Cannot schedule before acceptance
    early_schedule = await client.post(
        f"/api/v1/learning-requests/{lr_id}/schedule",
        headers={"Authorization": f"Bearer {mentor_tok}"},
        json={"scheduled_start": (datetime.now(UTC) + timedelta(days=1)).isoformat()},
    )
    assert early_schedule.status_code == 400

    # Mentor accepts -> ACCEPTED + notification to learner
    acc_res = await client.post(
        f"/api/v1/learning-requests/{lr_id}/accept",
        headers={"Authorization": f"Bearer {mentor_tok}"},
    )
    assert acc_res.status_code == 200
    assert acc_res.json()["status"] == "accepted"

    # Mentor schedules -> SCHEDULED + creates SkillSession + notification to learner
    sched_res = await client.post(
        f"/api/v1/learning-requests/{lr_id}/schedule",
        headers={"Authorization": f"Bearer {mentor_tok}"},
        json={
            "scheduled_start": (datetime.now(UTC) + timedelta(days=2)).isoformat(),
            "session_duration_minutes": 45,
            "meeting_link": "https://meet.google.com/abc-defg-hij",
        },
    )
    assert sched_res.status_code == 200
    assert sched_res.json()["status"] == "scheduled"
    session_id = sched_res.json()["skill_session_id"]
    assert session_id is not None

    # First completion confirmation by learner -> stays scheduled & notifies mentor
    c1 = await client.post(
        f"/api/v1/learning-requests/{lr_id}/confirm-completion",
        headers={"Authorization": f"Bearer {learner_tok}"},
    )
    assert c1.status_code == 200
    assert c1.json()["status"] == "scheduled"
    assert c1.json()["learner_confirmed_completion"] is True

    mentor_notifs = await client.get(
        "/api/v1/notifications",
        headers={"Authorization": f"Bearer {mentor_tok}"},
    )
    assert any(
        n["event_type"] == "session_confirmation_required" for n in mentor_notifs.json()["items"]
    )

    # Second completion confirmation by mentor -> COMPLETED + credit transfer + SkillSession updated
    c2 = await client.post(
        f"/api/v1/learning-requests/{lr_id}/confirm-completion",
        headers={"Authorization": f"Bearer {mentor_tok}"},
    )
    assert c2.status_code == 200
    assert c2.json()["status"] == "completed"

    async with db_session_factory() as db:
        learner = (
            await db.execute(select(User).where(User.id == uuid.UUID(learner_id)))
        ).scalar_one()
        mentor = (
            await db.execute(select(User).where(User.id == uuid.UUID(mentor_id)))
        ).scalar_one()
        sess = (
            await db.execute(select(SkillSession).where(SkillSession.id == uuid.UUID(session_id)))
        ).scalar_one()
        assert learner.credit_balance == 0
        assert mentor.credit_balance == 20
        assert sess.status == "completed"

    # Audit history contains full transition trail
    audit = await client.get(
        f"/api/v1/learning-requests/{lr_id}/audit",
        headers={"Authorization": f"Bearer {learner_tok}"},
    )
    assert audit.status_code == 200
    assert [a["action"] for a in audit.json()] == [
        "created",
        "accepted",
        "scheduled",
        "completion_confirmed_partial",
        "completed",
    ]

    # Mark all notifications read for learner
    learner_notifs = await client.get(
        "/api/v1/notifications",
        headers={"Authorization": f"Bearer {learner_tok}"},
    )
    events = {n["event_type"] for n in learner_notifs.json()["items"]}
    assert {"request_accepted", "session_scheduled"}.issubset(events)

    read_all = await client.post(
        "/api/v1/notifications/read-all",
        headers={"Authorization": f"Bearer {learner_tok}"},
    )
    assert read_all.status_code == 200
    after_read = await client.get(
        "/api/v1/notifications?unread_only=true",
        headers={"Authorization": f"Bearer {learner_tok}"},
    )
    assert after_read.json()["unread_count"] == 0

    # Dispute completed session
    dispute = await client.post(
        f"/api/v1/learning-requests/{lr_id}/dispute",
        headers={"Authorization": f"Bearer {learner_tok}"},
        json={"reason": "Session ended early before covering interfaces."},
    )
    assert dispute.status_code == 200
    assert dispute.json()["status"] == "disputed"

    # Now learner has 0 credits -> creating a 10-credit request fails (400)
    over_budget = await client.post(
        "/api/v1/learning-requests",
        headers={"Authorization": f"Bearer {learner_tok}"},
        json={
            "mentor_id": mentor_id,
            "skill_id": skill_id,
            "title": "Insufficient Credit Request",
            "description": "Should fail with 400 when wallet has 0 credits.",
        },
    )
    assert over_budget.status_code == 400

    # Mentor (20 credits) sends cancel/reject test requests to outsider
    req2 = await client.post(
        "/api/v1/learning-requests",
        headers={"Authorization": f"Bearer {mentor_tok}"},
        json={
            "mentor_id": learner_id,
            "skill_id": skill_id,
            "title": "Second Java Session",
            "description": "Follow-up generics discussion.",
        },
    )
    lr2_id = req2.json()["id"]
    cancel_res = await client.post(
        f"/api/v1/learning-requests/{lr2_id}/cancel",
        headers={"Authorization": f"Bearer {mentor_tok}"},
        json={"reason": "Schedule conflict"},
    )
    assert cancel_res.status_code == 200
    assert cancel_res.json()["status"] == "cancelled"

    learner_notifs_2 = await client.get(
        "/api/v1/notifications",
        headers={"Authorization": f"Bearer {learner_tok}"},
    )
    assert any(n["event_type"] == "session_cancelled" for n in learner_notifs_2.json()["items"])

    req3 = await client.post(
        "/api/v1/learning-requests",
        headers={"Authorization": f"Bearer {mentor_tok}"},
        json={
            "mentor_id": learner_id,
            "skill_id": skill_id,
            "title": "Third Java Session",
            "description": "Multithreading fundamentals.",
        },
    )
    lr3_id = req3.json()["id"]
    rej_res = await client.post(
        f"/api/v1/learning-requests/{lr3_id}/reject",
        headers={"Authorization": f"Bearer {learner_tok}"},
        json={"reason": "Busy with mid-semester exams"},
    )
    assert rej_res.status_code == 200
    assert rej_res.json()["status"] == "rejected"
