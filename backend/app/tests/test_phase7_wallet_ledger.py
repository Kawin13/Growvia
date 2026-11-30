"""Phase 7 financial-integrity tests: wallet ledger, holds, settlement, disputes & concurrency."""
import asyncio
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.exceptions import ConflictError
from app.models.skill import Skill, SkillCategory
from app.models.user import User, UserRole
from app.services.wallet_service import WalletService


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


async def _seed_skills(db_session_factory: async_sessionmaker[AsyncSession]) -> tuple[str, str]:
    async with db_session_factory() as db:
        cat = SkillCategory(slug="programming", name="Programming", display_order=1)
        db.add(cat)
        await db.flush()
        s1 = Skill(slug="python", name="Python", category=cat.slug, category_id=cat.id)
        s2 = Skill(slug="sql", name="SQL", category=cat.slug, category_id=cat.id)
        db.add_all([s1, s2])
        await db.commit()
        return str(s1.id), str(s2.id)


@pytest.mark.asyncio
async def test_wallet_hold_settlement_cancel_release_and_duplicate_prevention(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    s1_id, s2_id = await _seed_skills(db_session_factory)
    learner_tok, learner_id = await _register(
        client, "Aarav Learner", "aarav_w", "aarav.w@iitm.ac.in"
    )
    mentor_tok, mentor_id = await _register(
        client, "Diya Mentor", "diya_w", "diya.w@iitm.ac.in"
    )

    # 1. Initial wallet provisioned with starter_grant (10 credits)
    w_res = await client.get(
        "/api/v1/wallet/me",
        headers={"Authorization": f"Bearer {learner_tok}"},
    )
    assert w_res.status_code == 200
    assert w_res.json()["available_balance"] == 10
    assert w_res.json()["held_balance"] == 0

    # Student cannot self-modify credit_balance via profile update or admin endpoints
    patch_self = await client.patch(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {learner_tok}"},
        json={"full_name": "Aarav Learner", "credit_balance": 9999},
    )
    assert patch_self.status_code == 200
    assert patch_self.json()["credit_balance"] == 10

    forbid_adj = await client.post(
        "/api/v1/admin/wallet/adjust",
        headers={"Authorization": f"Bearer {learner_tok}"},
        json={"user_id": learner_id, "delta": 500, "reason": "Hack attempt"},
    )
    assert forbid_adj.status_code == 403

    # 2. Request -> Accept places hold (available 10->0, held 0->10)
    # Even if client tries passing tampered credit_cost=0, server policy enforces 10!
    lr_res = await client.post(
        "/api/v1/learning-requests",
        headers={"Authorization": f"Bearer {learner_tok}"},
        json={
            "mentor_id": mentor_id,
            "skill_id": s1_id,
            "title": "Python Decorators Deep Dive",
            "description": "Learn closure wrappers and functools.wraps.",
            "credit_cost": 0,
        },
    )
    assert lr_res.status_code == 201
    lr_id = lr_res.json()["id"]
    assert lr_res.json()["credit_cost"] == 10

    acc = await client.post(
        f"/api/v1/learning-requests/{lr_id}/accept",
        headers={"Authorization": f"Bearer {mentor_tok}"},
    )
    assert acc.status_code == 200

    w_held = (
        await client.get("/api/v1/wallet/me", headers={"Authorization": f"Bearer {learner_tok}"})
    ).json()
    assert w_held["available_balance"] == 0
    assert w_held["held_balance"] == 10
    assert w_held["pending_transactions_count"] == 1

    # Cancel -> Hold released back to available_balance (0->10)
    cancel_res = await client.post(
        f"/api/v1/learning-requests/{lr_id}/cancel",
        headers={"Authorization": f"Bearer {learner_tok}"},
        json={"reason": "Rescheduling next week"},
    )
    assert cancel_res.status_code == 200

    w_released = (
        await client.get("/api/v1/wallet/me", headers={"Authorization": f"Bearer {learner_tok}"})
    ).json()
    assert w_released["available_balance"] == 10
    assert w_released["held_balance"] == 0

    # 3. Full settlement flow: PENDING -> ACCEPTED -> SCHEDULED -> COMPLETED
    lr2 = (
        await client.post(
            "/api/v1/learning-requests",
            headers={"Authorization": f"Bearer {learner_tok}"},
            json={
                "mentor_id": mentor_id,
                "skill_id": s2_id,
                "title": "PostgreSQL Indexing & Locks",
                "description": "Master B-Tree indexes and FOR UPDATE locks.",
            },
        )
    ).json()["id"]
    await client.post(
        f"/api/v1/learning-requests/{lr2}/accept",
        headers={"Authorization": f"Bearer {mentor_tok}"},
    )
    await client.post(
        f"/api/v1/learning-requests/{lr2}/schedule",
        headers={"Authorization": f"Bearer {mentor_tok}"},
        json={"scheduled_start": (datetime.now(UTC) + timedelta(days=1)).isoformat()},
    )
    await client.post(
        f"/api/v1/learning-requests/{lr2}/confirm-completion",
        headers={"Authorization": f"Bearer {learner_tok}"},
    )
    # Duplicate confirmation from same learner rejected!
    dup_confirm = await client.post(
        f"/api/v1/learning-requests/{lr2}/confirm-completion",
        headers={"Authorization": f"Bearer {learner_tok}"},
    )
    assert dup_confirm.status_code == 400

    # Mentor confirms -> atomic settlement: learner spent=10, mentor earned=10 (balance=20)
    await client.post(
        f"/api/v1/learning-requests/{lr2}/confirm-completion",
        headers={"Authorization": f"Bearer {mentor_tok}"},
    )
    w_learner_end = (
        await client.get("/api/v1/wallet/me", headers={"Authorization": f"Bearer {learner_tok}"})
    ).json()
    w_mentor_end = (
        await client.get("/api/v1/wallet/me", headers={"Authorization": f"Bearer {mentor_tok}"})
    ).json()
    assert w_learner_end["available_balance"] == 0
    assert w_learner_end["held_balance"] == 0
    assert w_learner_end["total_spent"] == 10
    assert w_mentor_end["available_balance"] == 20
    assert w_mentor_end["total_earned"] == 10

    # Double-settlement idempotency guard at service level
    async with db_session_factory() as db:
        with pytest.raises(ConflictError):
            await WalletService(db).settle_hold(
                learner_id=uuid.UUID(learner_id),
                mentor_id=uuid.UUID(mentor_id),
                earn_amount=10,
                reference_session_id=None,
                reference_request_id=uuid.UUID(lr2),
                description="Duplicate settlement attempt",
                idempotency_key=f"settle:lr:{lr2}",
                actor_id=uuid.UUID(mentor_id),
            )

    # Insufficient balance prevents creating another 10-credit session
    insufficient = await client.post(
        "/api/v1/learning-sessions",
        headers={"Authorization": f"Bearer {learner_tok}"},
        json={
            "mentor_id": mentor_id,
            "skill_id": s1_id,
            "title": "Blocked Insufficient Balance",
            "agenda": "Should fail with 400",
            "scheduled_start": (datetime.now(UTC) + timedelta(days=3)).isoformat(),
        },
    )
    assert insufficient.status_code == 400

    # Verify learner ledger history records starter_grant, hold, hold_release & settlement_debit
    txs = (
        await client.get(
            "/api/v1/wallet/me/transactions",
            headers={"Authorization": f"Bearer {learner_tok}"},
        )
    ).json()["items"]
    tx_types = {t["transaction_type"] for t in txs}
    assert {"starter_grant", "hold", "hold_release", "settlement_debit"}.issubset(tx_types)


@pytest.mark.asyncio
async def test_concurrent_double_spending_prevention_dispute_freeze_and_admin_ops(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    s1_id, s2_id = await _seed_skills(db_session_factory)
    learner_tok, learner_id = await _register(
        client, "Rohan Race", "rohan_r", "rohan.r@iitm.ac.in"
    )
    mentor_a_tok, mentor_a_id = await _register(
        client, "Mentor One", "mentor_1", "m1@iitm.ac.in"
    )
    mentor_b_tok, mentor_b_id = await _register(
        client, "Mentor Two", "mentor_2", "m2@iitm.ac.in"
    )
    admin_tok, admin_id = await _register(
        client, "Finance Admin", "fin_admin", "finadmin@growvia.in"
    )

    async with db_session_factory() as db:
        admin_user = (
            await db.execute(select(User).where(User.id == uuid.UUID(admin_id)))
        ).scalar_one()
        admin_user.role = UserRole.ADMIN.value
        await db.commit()

    # 1. Double-spending race test: Learner (10 credits) submits 2 requests for distinct skills
    lr_a = (
        await client.post(
            "/api/v1/learning-requests",
            headers={"Authorization": f"Bearer {learner_tok}"},
            json={
                "mentor_id": mentor_a_id,
                "skill_id": s1_id,
                "title": "Race Request A",
                "description": "Concurrent acceptance race test A",
            },
        )
    ).json()["id"]
    lr_b = (
        await client.post(
            "/api/v1/learning-requests",
            headers={"Authorization": f"Bearer {learner_tok}"},
            json={
                "mentor_id": mentor_b_id,
                "skill_id": s2_id,
                "title": "Race Request B",
                "description": "Concurrent acceptance race test B",
            },
        )
    ).json()["id"]

    # Both mentors accept concurrently: only ONE hold can succeed; the other must fail!
    res_a, res_b = await asyncio.gather(
        client.post(
            f"/api/v1/learning-requests/{lr_a}/accept",
            headers={"Authorization": f"Bearer {mentor_a_tok}"},
        ),
        client.post(
            f"/api/v1/learning-requests/{lr_b}/accept",
            headers={"Authorization": f"Bearer {mentor_b_tok}"},
        ),
    )
    statuses = sorted([res_a.status_code, res_b.status_code])
    assert statuses == [200, 400], f"Expected [200, 400], got {statuses}"

    winner_id = lr_a if res_a.status_code == 200 else lr_b
    loser_tok = mentor_b_tok if res_a.status_code == 200 else mentor_a_tok
    winner_tok = mentor_a_tok if res_a.status_code == 200 else mentor_b_tok

    w_after_race = (
        await client.get("/api/v1/wallet/me", headers={"Authorization": f"Bearer {learner_tok}"})
    ).json()
    assert w_after_race["available_balance"] == 0
    assert w_after_race["held_balance"] == 10

    # 2. Dispute freezes settlement; admin resolves via 50/50 split
    await client.post(
        f"/api/v1/learning-requests/{winner_id}/schedule",
        headers={"Authorization": f"Bearer {winner_tok}"},
        json={"scheduled_start": (datetime.now(UTC) + timedelta(days=1)).isoformat()},
    )
    disp_res = await client.post(
        f"/api/v1/learning-requests/{winner_id}/dispute",
        headers={"Authorization": f"Bearer {learner_tok}"},
        json={"reason": "Mentor missed the scheduled start time."},
    )
    assert disp_res.status_code == 200
    assert disp_res.json()["status"] == "disputed"

    disputes = (
        await client.get(
            "/api/v1/admin/disputes?status=open",
            headers={"Authorization": f"Bearer {admin_tok}"},
        )
    ).json()
    assert len(disputes) == 1
    dispute_id = disputes[0]["id"]

    resolved = await client.post(
        f"/api/v1/admin/disputes/{dispute_id}/resolve",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"outcome": "split", "resolution_note": "Split 5 credits each after partial call."},
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "resolved_split"

    w_after_split = (
        await client.get("/api/v1/wallet/me", headers={"Authorization": f"Bearer {learner_tok}"})
    ).json()
    assert w_after_split["available_balance"] == 5
    assert w_after_split["held_balance"] == 0

    # 3. Admin credit adjustment requires valid reason & policy update changes session price
    bad_adj = await client.post(
        "/api/v1/admin/wallet/adjust",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"user_id": learner_id, "delta": 20, "reason": "no"},
    )
    assert bad_adj.status_code == 422

    good_adj = await client.post(
        "/api/v1/admin/wallet/adjust",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"user_id": learner_id, "delta": 15, "reason": "Goodwill hackathon winner grant"},
    )
    assert good_adj.status_code == 201
    assert good_adj.json()["balance_after"] == 20

    pol_patch = await client.patch(
        "/api/v1/admin/policy",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"default_session_duration_minutes": 45, "learn_credits_per_session": 12},
    )
    assert pol_patch.status_code == 200
    assert pol_patch.json()["learn_credits_per_session"] == 12
    assert pol_patch.json()["default_session_duration_minutes"] == 45

    ledger = await client.get(
        "/api/v1/admin/ledger",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert ledger.status_code == 200
    assert ledger.json()["total"] >= 5
    assert loser_tok
