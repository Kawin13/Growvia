"""Phase 8 tests: multi-dimensional reviews, anti-farming reputation, badges & portfolio."""
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.safety import SkillSession, UserBlock
from app.models.skill import Skill, SkillCategory
from app.models.user import User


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


async def _seed_skill(db_session_factory: async_sessionmaker[AsyncSession]) -> str:
    async with db_session_factory() as db:
        cat = SkillCategory(slug="phase8-prog", name="Programming", display_order=1)
        db.add(cat)
        await db.flush()
        skill = Skill(slug="fastapi-p8", name="FastAPI", category=cat.slug, category_id=cat.id)
        db.add(skill)
        await db.commit()
        return str(skill.id)


async def _create_completed_session(
    db_session_factory: async_sessionmaker[AsyncSession],
    mentor_id: str,
    learner_id: str,
    skill_id: str,
    title: str = "FastAPI Architecture Session",
    status: str = "completed",
) -> str:
    async with db_session_factory() as db:
        now = datetime.now(UTC)
        sess = SkillSession(
            mentor_id=uuid.UUID(mentor_id),
            learner_id=uuid.UUID(learner_id),
            skill_id=uuid.UUID(skill_id),
            title=title,
            agenda="Walk through dependency injection and async SQLAlchemy.",
            duration_minutes=45,
            session_format="online",
            status=status,
            scheduled_start=now - timedelta(hours=2),
            scheduled_end=now - timedelta(hours=1),
            completed_at=now - timedelta(hours=1) if status == "completed" else None,
            learner_availability_confirmed=True,
            mentor_availability_confirmed=True,
            learner_completed=status == "completed",
            mentor_completed=status == "completed",
            credit_cost=10,
        )
        db.add(sess)
        await db.commit()
        return str(sess.id)


@pytest.mark.asyncio
async def test_reviews_validation_bidirectional_and_anti_duplication(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    skill_id = await _seed_skill(db_session_factory)
    mentor_tok, mentor_id = await _register(
        client, "Riya Mentor", "riya_p8", "riya.p8@annauniv.edu"
    )
    learner_tok, learner_id = await _register(
        client, "Karan Learner", "karan_p8", "karan.p8@annauniv.edu"
    )
    outsider_tok, _ = await _register(
        client, "Vikram Outsider", "vikram_p8", "vikram.p8@iitm.ac.in"
    )
    susp_tok, susp_id = await _register(
        client, "Suspended Peer", "susp_p8", "susp.p8@iitm.ac.in"
    )

    incomplete_sess = await _create_completed_session(
        db_session_factory, mentor_id, learner_id, skill_id, status="confirmed"
    )
    completed_sess = await _create_completed_session(
        db_session_factory, mentor_id, learner_id, skill_id, status="completed"
    )
    susp_sess = await _create_completed_session(
        db_session_factory, mentor_id, susp_id, skill_id, status="completed"
    )

    # 1. Incomplete session review rejected
    bad_status = await client.post(
        f"/api/v1/reputation/sessions/{incomplete_sess}/reviews",
        headers={"Authorization": f"Bearer {learner_tok}"},
        json={
            "rating": 5,
            "teaching_quality": 5,
            "communication": 5,
            "reliability": 5,
            "comment": "Too early!",
        },
    )
    assert bad_status.status_code == 400

    # 2. Non-participant review rejected
    outsider_res = await client.post(
        f"/api/v1/reputation/sessions/{completed_sess}/reviews",
        headers={"Authorization": f"Bearer {outsider_tok}"},
        json={
            "rating": 5,
            "teaching_quality": 5,
            "communication": 5,
            "reliability": 5,
            "comment": "Not my session",
        },
    )
    assert outsider_res.status_code == 403

    # 3. Suspended account review rejected
    async with db_session_factory() as db:
        susp_user = await db.get(User, uuid.UUID(susp_id))
        assert susp_user is not None
        susp_user.is_suspended = True
        await db.commit()

    susp_res = await client.post(
        f"/api/v1/reputation/sessions/{susp_sess}/reviews",
        headers={"Authorization": f"Bearer {susp_tok}"},
        json={"rating": 4, "teaching_quality": 4, "communication": 4, "reliability": 4},
    )
    assert susp_res.status_code == 403

    # 4. Both learner -> mentor AND mentor -> learner can submit multi-dimensional reviews
    learner_rev = await client.post(
        f"/api/v1/reputation/sessions/{completed_sess}/reviews",
        headers={"Authorization": f"Bearer {learner_tok}"},
        json={
            "rating": 5,
            "teaching_quality": 5,
            "communication": 4,
            "reliability": 5,
            "comment": "Super clear breakdown of async FastAPI dependencies.",
        },
    )
    assert learner_rev.status_code == 201, learner_rev.text
    rev_data = learner_rev.json()
    assert rev_data["teaching_quality"] == 5
    assert rev_data["communication"] == 4
    assert rev_data["reliability"] == 5

    mentor_rev = await client.post(
        f"/api/v1/learning-sessions/{completed_sess}/reviews",
        headers={"Authorization": f"Bearer {mentor_tok}"},
        json={
            "rating": 5,
            "teaching_quality": 4,
            "communication": 5,
            "reliability": 5,
            "comment": "Came prepared with great questions.",
        },
    )
    assert mentor_rev.status_code == 201, mentor_rev.text

    # 5. Duplicate review prevented
    dup_res = await client.post(
        f"/api/v1/reputation/sessions/{completed_sess}/reviews",
        headers={"Authorization": f"Bearer {learner_tok}"},
        json={"rating": 5, "teaching_quality": 5, "communication": 5, "reliability": 5},
    )
    assert dup_res.status_code == 409


@pytest.mark.asyncio
async def test_reputation_anti_farming_and_condition_gated_badges(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    skill_id = await _seed_skill(db_session_factory)
    mentor_tok, mentor_id = await _register(
        client, "Neha Mentor", "neha_p8", "neha.p8@vit.ac.in"
    )
    l1_tok, l1_id = await _register(client, "Peer One", "peer1_p8", "p1.p8@vit.ac.in")
    l2_tok, l2_id = await _register(client, "Peer Two", "peer2_p8", "p2.p8@vit.ac.in")
    l3_tok, l3_id = await _register(client, "Peer Three", "peer3_p8", "p3.p8@vit.ac.in")

    # 0. Brand-new profile: never fabricate review counts or averages
    zero_rep = await client.get(
        "/api/v1/reputation/me",
        headers={"Authorization": f"Bearer {mentor_tok}"},
    )
    assert zero_rep.status_code == 200
    z = zero_rep.json()
    assert z["reputation_score"] == 0.0
    assert z["reviews_count"] == 0
    assert z["average_overall_rating"] is None
    assert z["average_teaching_quality"] is None
    assert z["reliability_rate"] is None
    assert z["earned_badges_count"] == 0

    # 1. Anti-farming: 6 unreviewed teaching sessions yield capped score & First Contributor only
    unreviewed_sessions = []
    for idx in range(6):
        peer = [l1_id, l2_id, l3_id][idx % 3]
        sid = await _create_completed_session(
            db_session_factory, mentor_id, peer, skill_id, title=f"Unreviewed #{idx + 1}"
        )
        unreviewed_sessions.append(sid)

    raw_rep = (
        await client.get(
            "/api/v1/reputation/me",
            headers={"Authorization": f"Bearer {mentor_tok}"},
        )
    ).json()
    assert raw_rep["teaching_contributions_count"] == 6
    assert raw_rep["reviews_count"] == 0
    assert raw_rep["average_overall_rating"] is None
    assert raw_rep["reputation_score"] < 45.0
    earned_slugs = {b["badge"]["slug"] for b in raw_rep["badges"]}
    assert earned_slugs == {"first-contributor"}

    # 2. Add 3 strong peer reviews -> unlocks Helpful Peer & Knowledge Sharer (5+ taught & avg>=4)
    for tok, sid in zip([l1_tok, l2_tok, l3_tok], unreviewed_sessions[:3], strict=True):
        rv = await client.post(
            f"/api/v1/reputation/sessions/{sid}/reviews",
            headers={"Authorization": f"Bearer {tok}"},
            json={
                "rating": 5,
                "teaching_quality": 5,
                "communication": 4,
                "reliability": 5,
                "comment": "Excellent mentoring!",
            },
        )
        assert rv.status_code == 201

    reviewed_rep = (
        await client.get(
            "/api/v1/reputation/me",
            headers={"Authorization": f"Bearer {mentor_tok}"},
        )
    ).json()
    assert reviewed_rep["reviews_count"] == 3
    assert reviewed_rep["average_overall_rating"] == 5.0
    assert reviewed_rep["average_teaching_quality"] == 5.0
    assert reviewed_rep["reputation_score"] > raw_rep["reputation_score"]
    assert reviewed_rep["reputation_score"] >= 80.0
    earned_after_reviews = {b["badge"]["slug"] for b in reviewed_rep["badges"]}
    assert {"first-contributor", "helpful-peer", "knowledge-sharer"}.issubset(
        earned_after_reviews
    )
    assert "consistent-learner" not in earned_after_reviews

    # 3. Consistent Learner unlocks strictly when l1 completes 3rd learning session
    # l1 had 2 sessions above; verify NOT awarded at 2:
    l1_rep_2 = (
        await client.get(
            "/api/v1/reputation/me",
            headers={"Authorization": f"Bearer {l1_tok}"},
        )
    ).json()
    assert l1_rep_2["learning_sessions_count"] == 2
    assert "consistent-learner" not in {b["badge"]["slug"] for b in l1_rep_2["badges"]}

    await _create_completed_session(
        db_session_factory, mentor_id, l1_id, skill_id, title="3rd Learning Session"
    )
    l1_rep_3 = (
        await client.get(
            "/api/v1/reputation/me",
            headers={"Authorization": f"Bearer {l1_tok}"},
        )
    ).json()
    assert l1_rep_3["learning_sessions_count"] == 3
    assert "consistent-learner" in {b["badge"]["slug"] for b in l1_rep_3["badges"]}

    # 4. Project Collaborator requires 2 public portfolio items + >=1 completed session
    p1 = await client.post(
        "/api/v1/portfolio/me/items",
        headers={"Authorization": f"Bearer {l1_tok}"},
        json={
            "item_type": "project",
            "title": "Campus Peer Study Scheduler",
            "description": "Built a React + FastAPI booking widget.",
            "is_public": True,
        },
    )
    assert p1.status_code == 201
    # Private 2nd item must NOT unlock Project Collaborator!
    p2_priv = await client.post(
        "/api/v1/portfolio/me/items",
        headers={"Authorization": f"Bearer {l1_tok}"},
        json={
            "item_type": "completed_challenge",
            "title": "Private Graph Challenge",
            "description": "Completed Dijkstra challenge privately.",
            "is_public": False,
        },
    )
    assert p2_priv.status_code == 201
    l1_mid = (
        await client.get(
            "/api/v1/reputation/me",
            headers={"Authorization": f"Bearer {l1_tok}"},
        )
    ).json()
    assert "project-collaborator" not in {b["badge"]["slug"] for b in l1_mid["badges"]}

    # Flip 2nd item public -> unlocks Project Collaborator
    patch_pub = await client.patch(
        f"/api/v1/portfolio/me/items/{p2_priv.json()['id']}",
        headers={"Authorization": f"Bearer {l1_tok}"},
        json={"is_public": True},
    )
    assert patch_pub.status_code == 200
    l1_final = (
        await client.get(
            "/api/v1/reputation/me",
            headers={"Authorization": f"Bearer {l1_tok}"},
        )
    ).json()
    assert "project-collaborator" in {b["badge"]["slug"] for b in l1_final["badges"]}


@pytest.mark.asyncio
async def test_portfolio_crud_privacy_controls_self_reported_labels_and_export(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    skill_id = await _seed_skill(db_session_factory)
    owner_tok, owner_id = await _register(
        client, "Meera Student", "meera_p8", "meera.p8@nitk.edu.in"
    )
    same_campus_tok, _ = await _register(
        client, "Rohan NITK", "rohan_p8", "rohan.p8@nitk.edu.in"
    )
    other_tok, other_id = await _register(
        client, "Tanya VIT", "tanya_p8", "tanya.p8@vit.ac.in"
    )

    # Set colleges so campus_only visibility can be tested accurately
    await client.patch(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {owner_tok}"},
        json={"college_name": "NIT Surathkal", "profile_visibility": "public"},
    )
    await client.patch(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {same_campus_tok}"},
        json={"college_name": "NIT Surathkal"},
    )
    await client.patch(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {other_tok}"},
        json={"college_name": "VIT Vellore"},
    )

    # Create public certification & private milestone; server enforces self_reported status
    cert_res = await client.post(
        "/api/v1/portfolio/me/items",
        headers={"Authorization": f"Bearer {owner_tok}"},
        json={
            "item_type": "certification",
            "title": "Cloud Foundations Study Track",
            "description": "Completed self-paced cloud architecture modules.",
            "organization_or_issuer": "OpenCourseWare",
            "skill_id": skill_id,
            "is_public": True,
            "verification_status": "verified",
        },
    )
    assert cert_res.status_code == 201, cert_res.text
    assert cert_res.json()["verification_status"] == "self_reported"

    priv_res = await client.post(
        "/api/v1/portfolio/me/items",
        headers={"Authorization": f"Bearer {owner_tok}"},
        json={
            "item_type": "learning_milestone",
            "title": "Draft Research Notes (Private)",
            "description": "Private notes on distributed consensus.",
            "is_public": False,
        },
    )
    assert priv_res.status_code == 201
    priv_id = priv_res.json()["id"]

    # Non-owner cannot modify or delete owner's item
    forbid_edit = await client.patch(
        f"/api/v1/portfolio/me/items/{priv_id}",
        headers={"Authorization": f"Bearer {other_tok}"},
        json={"title": "Hacked Title"},
    )
    assert forbid_edit.status_code == 403

    # Owner sees both items; other peer sees only public item
    owner_bundle = (
        await client.get(
            "/api/v1/portfolio/meera_p8",
            headers={"Authorization": f"Bearer {owner_tok}"},
        )
    ).json()
    assert len(owner_bundle["items"]) == 2

    public_bundle = await client.get(
        "/api/v1/portfolio/meera_p8",
        headers={"Authorization": f"Bearer {other_tok}"},
    )
    assert public_bundle.status_code == 200
    bundle_json = public_bundle.json()
    assert len(bundle_json["items"]) == 1
    assert bundle_json["items"][0]["title"] == "Cloud Foundations Study Track"
    assert bundle_json["items"][0]["verification_status"] == "self_reported"
    assert "email" not in bundle_json

    # Export Markdown & JSON honestly label self-reported items and omit private data
    md_res = await client.get("/api/v1/portfolio/meera_p8/export?format=markdown")
    assert md_res.status_code == 200
    assert "Self-reported (not professionally certified)" in md_res.text
    assert "meera.p8@nitk.edu.in" not in md_res.text

    json_res = await client.get("/api/v1/portfolio/meera_p8/export?format=json")
    assert json_res.status_code == 200
    assert "attachment;" in json_res.headers["content-disposition"]

    # Campus-only privacy enforcement
    await client.patch(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {owner_tok}"},
        json={"profile_visibility": "campus_only"},
    )
    assert (await client.get("/api/v1/portfolio/meera_p8")).status_code == 403
    assert (
        await client.get(
            "/api/v1/portfolio/meera_p8",
            headers={"Authorization": f"Bearer {other_tok}"},
        )
    ).status_code == 403
    assert (
        await client.get(
            "/api/v1/portfolio/meera_p8",
            headers={"Authorization": f"Bearer {same_campus_tok}"},
        )
    ).status_code == 200

    # Private visibility blocks even same-campus peer, allows owner
    await client.patch(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {owner_tok}"},
        json={"profile_visibility": "private"},
    )
    assert (
        await client.get(
            "/api/v1/portfolio/meera_p8",
            headers={"Authorization": f"Bearer {same_campus_tok}"},
        )
    ).status_code == 403
    assert (
        await client.get(
            "/api/v1/portfolio/meera_p8",
            headers={"Authorization": f"Bearer {owner_tok}"},
        )
    ).status_code == 200

    # Blocked peer cannot view even a public portfolio
    await client.patch(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {owner_tok}"},
        json={"profile_visibility": "public"},
    )
    async with db_session_factory() as db:
        db.add(UserBlock(blocker_id=uuid.UUID(owner_id), blocked_id=uuid.UUID(other_id)))
        await db.commit()
    assert (
        await client.get(
            "/api/v1/portfolio/meera_p8",
            headers={"Authorization": f"Bearer {other_tok}"},
        )
    ).status_code == 403

    # Delete owner's private item
    del_res = await client.delete(
        f"/api/v1/portfolio/me/items/{priv_id}",
        headers={"Authorization": f"Bearer {owner_tok}"},
    )
    assert del_res.status_code == 204
    items_after = (
        await client.get(
            "/api/v1/portfolio/me/items",
            headers={"Authorization": f"Bearer {owner_tok}"},
        )
    ).json()
    assert len(items_after) == 1
