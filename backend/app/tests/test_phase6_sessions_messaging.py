"""Phase 6 acceptance tests: sessions, overlaps, WebSockets, attachments & rate limits."""
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool
from starlette.websockets import WebSocketDisconnect

from app.core.config import get_settings
from app.core.database import Base, get_db
from app.main import create_app
from app.models.skill import Skill, SkillCategory
from app.models.user import User, UserRole
from app.services.messaging_service import reset_ws_rate_limits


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
        cat = SkillCategory(slug="web-development", name="Web Development", display_order=1)
        db.add(cat)
        await db.flush()
        skill = Skill(slug="fastapi", name="FastAPI", category=cat.slug, category_id=cat.id)
        db.add(skill)
        await db.commit()
        return str(skill.id)


@pytest.mark.asyncio
async def test_learning_session_scheduling_overlaps_reschedule_completion_reviews_and_alerts(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    skill_id = await _seed_skill(db_session_factory)
    learner_tok, learner_id = await _register(
        client, "Ananya Learner", "ananya_s", "ananya@iitm.ac.in"
    )
    mentor_tok, mentor_id = await _register(
        client, "Siddharth Mentor", "sid_m", "sid@iitm.ac.in"
    )
    peer_tok, peer_id = await _register(
        client, "Kabir Peer", "kabir_p", "kabir@iitm.ac.in"
    )

    slot_start = datetime.now(UTC) + timedelta(days=2)
    # 1. Create timezone-aware online learning session
    create_res = await client.post(
        "/api/v1/learning-sessions",
        headers={"Authorization": f"Bearer {learner_tok}"},
        json={
            "mentor_id": mentor_id,
            "skill_id": skill_id,
            "title": "FastAPI Dependency Injection Workshop",
            "agenda": "Cover async DB dependencies, JWT verification, and error envelopes.",
            "scheduled_start": slot_start.isoformat(),
            "duration_minutes": 60,
            "session_format": "online",
            "meeting_link": "https://meet.google.com/xyz-1234-abc",
            "credit_cost": 2,
        },
    )
    assert create_res.status_code == 201, create_res.text
    sess_id = create_res.json()["id"]
    assert create_res.json()["learner_availability_confirmed"] is True
    assert create_res.json()["mentor_availability_confirmed"] is False
    assert create_res.json()["conversation_id"] is not None

    # Mentor confirms availability -> transitions to CONFIRMED
    conf_res = await client.post(
        f"/api/v1/learning-sessions/{sess_id}/confirm-availability",
        headers={"Authorization": f"Bearer {mentor_tok}"},
    )
    assert conf_res.status_code == 200
    assert conf_res.json()["status"] == "confirmed"
    assert conf_res.json()["mentor_availability_confirmed"] is True

    # Overlapping session for the same mentor or learner is rejected (409 Conflict)
    overlap_res = await client.post(
        "/api/v1/learning-sessions",
        headers={"Authorization": f"Bearer {peer_tok}"},
        json={
            "mentor_id": mentor_id,
            "skill_id": skill_id,
            "title": "Overlapping Slot",
            "agenda": "Should collide with Siddharth's confirmed slot.",
            "scheduled_start": (slot_start + timedelta(minutes=30)).isoformat(),
            "duration_minutes": 60,
            "session_format": "in_person",
            "location": "IITM Central Library Room 204",
        },
    )
    assert overlap_res.status_code == 409

    # Non-overlapping slot succeeds (in-person requires location)
    free_slot = slot_start + timedelta(hours=3)
    in_person_res = await client.post(
        "/api/v1/learning-sessions",
        headers={"Authorization": f"Bearer {peer_tok}"},
        json={
            "mentor_id": mentor_id,
            "skill_id": skill_id,
            "title": "In-Person System Design Review",
            "agenda": "Whiteboard caching and database indexing.",
            "scheduled_start": free_slot.isoformat(),
            "duration_minutes": 45,
            "session_format": "in_person",
            "location": "Central Lecture Hall B",
        },
    )
    assert in_person_res.status_code == 201
    s2_id = in_person_res.json()["id"]

    # Rescheduling S2 into S1's slot fails with 409 conflict
    bad_resched = await client.post(
        f"/api/v1/learning-sessions/{s2_id}/reschedule",
        headers={"Authorization": f"Bearer {mentor_tok}"},
        json={"scheduled_start": slot_start.isoformat(), "duration_minutes": 60},
    )
    assert bad_resched.status_code == 409

    # Rescheduling S2 to a free slot succeeds, then cancel S2 cleanly
    good_resched = await client.post(
        f"/api/v1/learning-sessions/{s2_id}/reschedule",
        headers={"Authorization": f"Bearer {mentor_tok}"},
        json={
            "scheduled_start": (free_slot + timedelta(hours=2)).isoformat(),
            "duration_minutes": 60,
        },
    )
    assert good_resched.status_code == 200
    assert good_resched.json()["status"] == "scheduled"

    cancel_res = await client.post(
        f"/api/v1/learning-sessions/{s2_id}/cancel",
        headers={"Authorization": f"Bearer {peer_tok}"},
        json={"reason": "Class schedule shifted"},
    )
    assert cancel_res.status_code == 200
    assert cancel_res.json()["status"] == "cancelled"

    # Two-party completion confirmation -> credits + credit_transaction notifications
    p1 = await client.post(
        f"/api/v1/learning-sessions/{sess_id}/confirm-completion",
        headers={"Authorization": f"Bearer {learner_tok}"},
    )
    assert p1.status_code == 200
    assert p1.json()["status"] == "confirmed"

    p2 = await client.post(
        f"/api/v1/learning-sessions/{sess_id}/confirm-completion",
        headers={"Authorization": f"Bearer {mentor_tok}"},
    )
    assert p2.status_code == 200
    assert p2.json()["status"] == "completed"

    # Submit verified review -> creates review notification
    rev_res = await client.post(
        f"/api/v1/learning-sessions/{sess_id}/reviews",
        headers={"Authorization": f"Bearer {learner_tok}"},
        json={"rating": 5, "comment": "Super helpful FastAPI walkthrough!"},
    )
    assert rev_res.status_code == 201

    mentor_notifs = await client.get(
        "/api/v1/notifications",
        headers={"Authorization": f"Bearer {mentor_tok}"},
    )
    mentor_events = {n["event_type"] for n in mentor_notifs.json()["items"]}
    assert {"session_request", "credit_transaction", "review_received"}.issubset(mentor_events)

    # Admin sends persistent administrative alert notification
    async with db_session_factory() as db:
        admin_user = (
            await db.execute(select(User).where(User.id == uuid.UUID(peer_id)))
        ).scalar_one()
        admin_user.role = UserRole.ADMIN.value
        await db.commit()

    alert_res = await client.post(
        "/api/v1/admin/alerts",
        headers={"Authorization": f"Bearer {peer_tok}"},
        json={
            "target_user_id": learner_id,
            "title": "Campus Verification Reminder",
            "body": "Please upload your semester bonafide to earn the verified badge.",
        },
    )
    assert alert_res.status_code == 201
    learner_notifs = await client.get(
        "/api/v1/notifications",
        headers={"Authorization": f"Bearer {learner_tok}"},
    )
    learner_events = {n["event_type"] for n in learner_notifs.json()["items"]}
    assert {"credit_transaction", "admin_alert"}.issubset(learner_events)

    # Dispute completed session & verify session history endpoint
    disp = await client.post(
        f"/api/v1/learning-sessions/{sess_id}/dispute",
        headers={"Authorization": f"Bearer {learner_tok}"},
        json={"reason": "Recording link was not shared afterward."},
    )
    assert disp.status_code == 200
    assert disp.json()["status"] == "disputed"

    history = await client.get(
        "/api/v1/learning-sessions",
        headers={"Authorization": f"Bearer {learner_tok}"},
    )
    assert history.status_code == 200
    assert history.json()["total"] == 1


def test_websocket_realtime_messaging_persistence_auth_attachments_and_rate_limits(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Sync TestClient exercising real FastAPI WebSockets, concurrency, persistence & security."""
    monkeypatch.setenv("SUPABASE_URL", "")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "")
    get_settings.cache_clear()
    reset_ws_rate_limits()

    # Build isolated in-memory engine inside TestClient portal cleanly
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    from app.tests.conftest import InMemoryAsyncRedis

    fake_redis = InMemoryAsyncRedis()

    async def _fake_redis():
        return fake_redis

    monkeypatch.setattr("app.api.deps.init_redis", _fake_redis)
    monkeypatch.setattr("app.api.v1.endpoints.auth.init_redis", _fake_redis)
    monkeypatch.setattr("app.core.rate_limit.init_redis", _fake_redis)
    monkeypatch.setattr("app.services.messaging_service.init_redis", _fake_redis)

    app = create_app()
    session_maker = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    async def override_get_db():
        async with session_maker() as sess:
            yield sess

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as client:
        # Initialize tables using the TestClient portal
        client.portal.call(lambda: _init_tables(engine))

        tok_a = client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Priya A",
                "username": "priya_ws",
                "email": "priya.ws@example.com",
                "password": "GrowviaPass#2026!",
            },
        ).json()["access_token"]
        res_b = client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Rohan B",
                "username": "rohan_ws",
                "email": "rohan.ws@example.com",
                "password": "GrowviaPass#2026!",
            },
        ).json()
        tok_b = res_b["access_token"]
        id_b = res_b["user"]["id"]

        tok_intruder = client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Intruder C",
                "username": "intruder_ws",
                "email": "intruder@example.com",
                "password": "GrowviaPass#2026!",
            },
        ).json()["access_token"]

        # Create direct 1-on-1 conversation
        conv_res = client.post(
            "/api/v1/messages/conversations",
            headers={"Authorization": f"Bearer {tok_a}"},
            json={"peer_id": id_b, "kind": "direct"},
        )
        assert conv_res.status_code == 200, conv_res.text
        conv_id = conv_res.json()["id"]

        # 1. Unauthorized WebSocket connections rejected (missing token & non-participant)
        with (
            pytest.raises(WebSocketDisconnect),
            client.websocket_connect(f"/api/v1/messages/ws/{conv_id}"),
        ):
            pass

        with pytest.raises(WebSocketDisconnect), client.websocket_connect(
            f"/api/v1/messages/ws/{conv_id}?token={tok_intruder}"
        ):
            pass

        # 2. Attachment upload validation (invalid magic bytes rejected, valid PNG accepted)
        bad_att = client.post(
            f"/api/v1/messages/conversations/{conv_id}/attachments",
            headers={"Authorization": f"Bearer {tok_a}"},
            files={"file": ("evil.png", b"not-a-real-png-script", "image/png")},
        )
        assert bad_att.status_code == 400

        valid_png = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
        good_att = client.post(
            f"/api/v1/messages/conversations/{conv_id}/attachments",
            headers={"Authorization": f"Bearer {tok_a}"},
            files={"file": ("diagram.png", valid_png, "image/png")},
        )
        assert good_att.status_code == 201
        att_id = good_att.json()["id"]

        # Intruder cannot download attachment (403); participant can (200)
        assert (
            client.get(
                f"/api/v1/messages/attachments/{att_id}",
                headers={"Authorization": f"Bearer {tok_intruder}"},
            ).status_code
            == 403
        )
        assert (
            client.get(
                f"/api/v1/messages/attachments/{att_id}",
                headers={"Authorization": f"Bearer {tok_b}"},
            ).status_code
            == 200
        )

        # 3. Concurrent WebSocket clients receive real-time persisted messages + read receipts
        with (
            client.websocket_connect(f"/api/v1/messages/ws/{conv_id}?token={tok_a}") as ws_a,
            client.websocket_connect(f"/api/v1/messages/ws/{conv_id}?token={tok_b}") as ws_b,
        ):
            ws_a.send_json(
                {
                    "type": "message",
                    "body": "Hey Rohan, check out this architecture diagram!",
                    "attachment_id": att_id,
                }
            )
            ev_a = ws_a.receive_json()
            ev_b = ws_b.receive_json()
            assert ev_a["type"] == "message"
            assert ev_b["type"] == "message"
            assert ev_b["message"]["body"] == "Hey Rohan, check out this architecture diagram!"
            assert ev_b["message"]["attachment_name"] == "diagram.png"

            # Empty message without attachment produces structured error event
            ws_a.send_json({"type": "message", "body": "   "})
            err_ev = ws_a.receive_json()
            assert err_ev["type"] == "error"
            assert err_ev["code"] == "BAD_REQUEST"

            # User B marks read over WS -> broadcasts read receipt to A
            ws_b.send_json({"type": "read"})
            read_ev_a = ws_a.receive_json()
            assert read_ev_a["type"] == "read"
            assert read_ev_a["reader_id"] == id_b

        # 4. After disconnect & reconnect, history & read status persist in PostgreSQL/SQLite
        hist = client.get(
            f"/api/v1/messages/conversations/{conv_id}/messages",
            headers={"Authorization": f"Bearer {tok_b}"},
        )
        assert hist.status_code == 200
        assert hist.json()["total"] == 1
        assert hist.json()["items"][0]["is_read"] is True
        assert "email" not in hist.json()["items"][0]["sender"]

        # Non-participant HTTP message history blocked
        assert (
            client.get(
                f"/api/v1/messages/conversations/{conv_id}/messages",
                headers={"Authorization": f"Bearer {tok_intruder}"},
            ).status_code
            == 403
        )

        # 5. Rate limiting over WebSocket (> 30 messages/minute)
        with client.websocket_connect(f"/api/v1/messages/ws/{conv_id}?token={tok_a}") as ws_a:
            hit_rate_limit = False
            for idx in range(32):
                ws_a.send_json({"type": "message", "body": f"Burst msg {idx}"})
                resp = ws_a.receive_json()
                if resp["type"] == "error" and resp["code"] == "RATE_LIMIT_EXCEEDED":
                    hit_rate_limit = True
                    break
            assert hit_rate_limit is True

        # 6. Blocking prevents further messaging & WS connection
        assert (
            client.post(
                f"/api/v1/users/{id_b}/block",
                headers={"Authorization": f"Bearer {tok_a}"},
            ).status_code
            == 201
        )
        assert (
            client.post(
                f"/api/v1/messages/conversations/{conv_id}/messages",
                headers={"Authorization": f"Bearer {tok_a}"},
                json={"body": "Should fail while blocked"},
            ).status_code
            == 403
        )
        with (
            pytest.raises(WebSocketDisconnect),
            client.websocket_connect(f"/api/v1/messages/ws/{conv_id}?token={tok_b}"),
        ):
            pass


async def _init_tables(engine) -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
