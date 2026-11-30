"""Phase 9 acceptance tests: admin dashboard metrics, RBAC, moderation, credits & colleges."""
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.college import College
from app.models.safety import SkillSession
from app.models.skill import Skill, SkillCategory
from app.models.user import User, UserRole
from app.models.wallet import SessionDispute


async def _register(
    client: AsyncClient,
    name: str,
    username: str,
    email: str,
    extra: dict | None = None,
) -> tuple[str, str]:
    payload = {
        "full_name": name,
        "username": username,
        "email": email,
        "password": "GrowviaPass#2026!",
        **(extra or {}),
    }
    res = await client.post("/api/v1/auth/register", json=payload)
    assert res.status_code == 201, res.text
    return res.json()["access_token"], res.json()["user"]["id"]


@pytest.mark.asyncio
async def test_admin_access_control_and_no_public_admin_registration(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    # Attempting to pass role="admin" on registration must NEVER create an admin account
    student_tok, student_id = await _register(
        client,
        "Attempt Admin",
        "attempt_p9",
        "attempt.p9@vit.ac.in",
        extra={"role": "admin"},
    )
    me_res = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {student_tok}"},
    )
    assert me_res.status_code == 200
    assert me_res.json()["role"] == UserRole.STUDENT.value

    # No public admin registration route exists
    no_route = await client.post(
        "/api/v1/auth/register-admin",
        json={"email": "hacker@evil.com", "password": "Password#123!"},
    )
    assert no_route.status_code == 404

    # Unauthenticated & student calls to admin routes are rejected
    assert (await client.get("/api/v1/admin/overview")).status_code == 401
    for path in (
        "/api/v1/admin/overview",
        "/api/v1/admin/users",
        "/api/v1/admin/reports",
        "/api/v1/admin/moderation-history",
        "/api/v1/admin/colleges",
    ):
        r = await client.get(path, headers={"Authorization": f"Bearer {student_tok}"})
        assert r.status_code == 403

    for method, path, body in (
        ("post", f"/api/v1/admin/users/{student_id}/suspend", {"reason": "Unauthorized"}),
        ("post", f"/api/v1/admin/users/{student_id}/restore", {"reason": "Unauthorized"}),
        (
            "post",
            "/api/v1/admin/wallet/adjust",
            {"user_id": student_id, "delta": 50, "reason": "Self grant attempt"},
        ),
        (
            "patch",
            "/api/v1/admin/policy",
            {"teach_credits_per_session": 99},
        ),
    ):
        r = await getattr(client, method)(
            path,
            headers={"Authorization": f"Bearer {student_tok}"},
            json=body,
        )
        assert r.status_code == 403

    # Moderator can inspect moderation routes, but strict ADMIN actions still require ADMIN role
    mod_tok, mod_id = await _register(
        client, "Campus Moderator", "mod_p9", "mod.p9@vit.ac.in"
    )
    async with db_session_factory() as db:
        mod_u = await db.get(User, uuid.UUID(mod_id))
        assert mod_u is not None
        mod_u.role = UserRole.MODERATOR.value
        await db.commit()

    assert (
        await client.get(
            "/api/v1/admin/overview",
            headers={"Authorization": f"Bearer {mod_tok}"},
        )
    ).status_code == 200
    assert (
        await client.post(
            f"/api/v1/admin/users/{student_id}/suspend",
            headers={"Authorization": f"Bearer {mod_tok}"},
            json={"reason": "Moderator cannot suspend directly"},
        )
    ).status_code == 403


@pytest.mark.asyncio
async def test_admin_dashboard_user_suspension_reports_and_moderation_history(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    admin_tok, admin_id = await _register(
        client, "Platform Admin", "admin_p9", "admin.p9@growvia.in"
    )
    alice_tok, alice_id = await _register(
        client, "Alice Student", "alice_p9", "alice.p9@annauniv.edu"
    )
    bob_tok, bob_id = await _register(
        client, "Bob Peer", "bob_p9", "bob.p9@annauniv.edu"
    )

    async with db_session_factory() as db:
        adm = await db.get(User, uuid.UUID(admin_id))
        alice = await db.get(User, uuid.UUID(alice_id))
        assert adm is not None and alice is not None
        adm.role = UserRole.ADMIN.value
        alice.email_verified = True
        cat = SkillCategory(slug="p9-prog", name="Programming", display_order=1)
        db.add(cat)
        await db.flush()
        skill = Skill(slug="p9-py", name="Python", category=cat.slug, category_id=cat.id)
        db.add(skill)
        await db.flush()
        skill_id = str(skill.id)

        now = datetime.now(UTC)
        db.add(
            SkillSession(
                mentor_id=uuid.UUID(alice_id),
                learner_id=uuid.UUID(bob_id),
                skill_id=skill.id,
                title="Completed Admin Stat Session",
                agenda="Check DB stats",
                duration_minutes=30,
                session_format="online",
                status="completed",
                scheduled_start=now - timedelta(hours=2),
                scheduled_end=now - timedelta(hours=1),
                completed_at=now - timedelta(hours=1),
                learner_completed=True,
                mentor_completed=True,
                credit_cost=10,
            )
        )
        db.add(
            SessionDispute(
                opened_by=uuid.UUID(bob_id),
                against_user_id=uuid.UUID(alice_id),
                reason="Peer joined 20 minutes late.",
                status="open",
            )
        )
        await db.commit()

    # Create a pending Quick Help, user report, and chat message report
    qh = await client.post(
        "/api/v1/quick-help",
        headers={"Authorization": f"Bearer {alice_tok}"},
        json={
            "title": "Need Python recursion help",
            "description": "Walk through tree traversal base cases.",
            "skill_id": skill_id,
            "difficulty_level": "beginner",
            "preferred_format": "one_on_one",
            "expires_at": (datetime.now(UTC) + timedelta(days=2)).isoformat(),
        },
    )
    assert qh.status_code == 201
    qh_id = qh.json()["id"]

    # Conversation + message report
    conv = await client.post(
        "/api/v1/messages/conversations",
        headers={"Authorization": f"Bearer {alice_tok}"},
        json={"peer_id": bob_id, "kind": "direct"},
    )
    assert conv.status_code == 200
    msg = await client.post(
        f"/api/v1/messages/conversations/{conv.json()['id']}/messages",
        headers={"Authorization": f"Bearer {bob_tok}"},
        json={"body": "Spam link attempt in chat"},
    )
    assert msg.status_code == 201
    msg_id = msg.json()["id"]

    rep_qh = await client.post(
        f"/api/v1/quick-help/{qh_id}/report",
        headers={"Authorization": f"Bearer {bob_tok}"},
        json={"reason": "Off-topic post", "details": "Needs moderator check"},
    )
    rep_user = await client.post(
        f"/api/v1/users/{bob_id}/report",
        headers={"Authorization": f"Bearer {alice_tok}"},
        json={"reason": "Harassment", "details": "Sent spam messages"},
    )
    rep_msg = await client.post(
        f"/api/v1/messages/{msg_id}/report",
        headers={"Authorization": f"Bearer {alice_tok}"},
        json={"reason": "Spam message", "details": "Unsolicited link"},
    )
    assert rep_qh.status_code == 201
    assert rep_user.status_code == 201
    assert rep_msg.status_code == 201

    # 1. Verify genuine DB metrics on /admin/overview
    ov = await client.get(
        "/api/v1/admin/overview",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert ov.status_code == 200, ov.text
    m = ov.json()
    assert m["total_users"] == 3
    assert m["email_verified_users"] == 1
    assert m["active_users"] == 3
    assert m["suspended_users"] == 0
    assert m["completed_sessions_count"] == 1
    assert m["pending_requests_count"] == 1
    assert m["open_disputes_count"] == 1
    assert m["open_reports_count"] == 3

    # 2. Search student & review verification/profile details
    search = await client.get(
        "/api/v1/admin/users?q=bob_p9",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert search.status_code == 200
    assert search.json()["total"] == 1
    assert search.json()["items"][0]["reports_against_count"] == 1

    detail = await client.get(
        f"/api/v1/admin/users/{bob_id}",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert detail.status_code == 200
    assert detail.json()["email"] == "bob.p9@annauniv.edu"
    assert detail.json()["reports_against_count"] == 1

    # 3. Resolve message report & suspend Bob cleanly; verify Bob is blocked afterward
    msg_reports = await client.get(
        "/api/v1/admin/reports?target_type=message&status=open",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert msg_reports.status_code == 200
    assert len(msg_reports.json()) == 1

    res_rep = await client.post(
        f"/api/v1/admin/reports/{rep_msg.json()['id']}/resolve",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={
            "status": "resolved",
            "resolution_note": "Confirmed spam message; account suspended.",
            "suspend_target_user": True,
        },
    )
    assert res_rep.status_code == 200
    assert res_rep.json()["status"] == "resolved"

    # Suspended user cannot create Quick Help
    blocked_qh = await client.post(
        "/api/v1/quick-help",
        headers={"Authorization": f"Bearer {bob_tok}"},
        json={
            "title": "Blocked while suspended",
            "description": "Should be rejected by active-account guard.",
            "skill_id": skill_id,
            "difficulty_level": "beginner",
            "preferred_format": "one_on_one",
            "expires_at": (datetime.now(UTC) + timedelta(days=1)).isoformat(),
        },
    )
    assert blocked_qh.status_code == 403

    # 4. Restore Bob and verify audit trail
    restored = await client.post(
        f"/api/v1/admin/users/{bob_id}/restore",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"reason": "Student acknowledged chat guidelines."},
    )
    assert restored.status_code == 200
    assert restored.json()["is_suspended"] is False

    # Cannot suspend own admin account
    self_susp = await client.post(
        f"/api/v1/admin/users/{admin_id}/suspend",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"reason": "Self test"},
    )
    assert self_susp.status_code == 400

    history = await client.get(
        "/api/v1/admin/moderation-history",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert history.status_code == 200
    actions = {(h["entity_type"], h["action"]) for h in history.json()}
    assert ("content_report", "resolved") in actions
    assert ("user", "suspended") in actions
    assert ("user", "restored") in actions


@pytest.mark.asyncio
async def test_admin_credit_anomaly_filter_and_college_update_merge(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    admin_tok, admin_id = await _register(
        client, "College Credit Admin", "cc_admin_p9", "ccadmin.p9@growvia.in"
    )
    student_tok, student_id = await _register(
        client, "Diya Campus", "diya_p9", "diya.p9@iitm.ac.in"
    )

    async with db_session_factory() as db:
        adm = await db.get(User, uuid.UUID(admin_id))
        assert adm is not None
        adm.role = UserRole.ADMIN.value

        canonical = College(
            name="IIT Madras",
            short_name="IITM",
            city="Chennai",
            state="Tamil Nadu",
            institution_type="engineering",
            verification_status="pending",
            verified_domains=["iitm.ac.in"],
        )
        duplicate = College(
            name="Indian Institute of Technology Madras (Dup)",
            city="Chennai",
            state="Tamil Nadu",
            institution_type="engineering",
            verification_status="verified",
            verified_domains=["smail.iitm.ac.in"],
        )
        db.add_all([canonical, duplicate])
        await db.commit()
        canonical_id = str(canonical.id)
        duplicate_id = str(duplicate.id)

    # Assign student to duplicate college
    assign_res = await client.patch(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {student_tok}"},
        json={"college_id": duplicate_id},
    )
    assert assign_res.status_code == 200

    # Admin updates canonical college verification status & short_name
    upd_col = await client.patch(
        f"/api/v1/admin/colleges/{canonical_id}",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"verification_status": "verified", "short_name": "IIT Madras"},
    )
    assert upd_col.status_code == 200
    assert upd_col.json()["verification_status"] == "verified"

    # Admin merges duplicate into canonical -> student reassigned & duplicate removed
    merge_res = await client.post(
        "/api/v1/admin/colleges/merge",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={
            "source_college_id": duplicate_id,
            "target_college_id": canonical_id,
            "reason": "Remove duplicate IITM entry",
        },
    )
    assert merge_res.status_code == 200, merge_res.text
    assert merge_res.json()["reassigned_accounts"] == 1

    st_after = await client.get(
        f"/api/v1/admin/users/{student_id}",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert st_after.json()["college_id"] == canonical_id
    assert st_after.json()["college_name"] == "IIT Madras"

    # Perform a large credit adjustment -> flagged under /admin/ledger?flagged_unusual=true
    adj = await client.post(
        "/api/v1/admin/wallet/adjust",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={
            "user_id": student_id,
            "delta": 40,
            "reason": "Campus Hackathon Runner-Up Credit Grant",
        },
    )
    assert adj.status_code == 201

    flagged = await client.get(
        "/api/v1/admin/ledger?flagged_unusual=true",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert flagged.status_code == 200
    assert any(
        tx["transaction_type"] == "admin_adjustment" and tx["amount"] == 40
        for tx in flagged.json()["items"]
    )

    history = await client.get(
        "/api/v1/admin/moderation-history",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    actions = {(h["entity_type"], h["action"]) for h in history.json()}
    assert ("college", "merged") in actions
    assert ("credit_wallet", "admin_adjusted") in actions
