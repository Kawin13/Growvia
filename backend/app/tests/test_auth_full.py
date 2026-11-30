"""Comprehensive Phase 2 authentication, security, session & Google OAuth tests."""
import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.core.rate_limit import reset_memory_rate_limits
from app.core.security import hash_password
from app.models.auth_token import AuthToken, AuthTokenPurpose
from app.models.refresh_token import RefreshToken
from app.models.user import User, UserRole
from app.tests.conftest import InMemoryOutboxEmailService


def _generate_rsa_pair():
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return private_key, private_key.public_key()


@pytest.mark.asyncio
async def test_register_duplicate_and_login_credentials(
    client: AsyncClient, outbox: InMemoryOutboxEmailService
) -> None:
    payload = {
        "full_name": "Ananya Iyer",
        "username": "ananya_iitm",
        "email": "ananya@smail.iitm.ac.in",
        "password": "StrongGrowviaPass!2026",
        "college_name": "IIT Madras",
        "graduation_year": 2027,
    }
    reg = await client.post("/api/v1/auth/register", json=payload)
    assert reg.status_code == 201
    data = reg.json()
    assert data["access_token"]
    assert data["user"]["email"] == "ananya@smail.iitm.ac.in"
    assert data["user"]["email_verified"] is False
    assert data["user"]["has_password"] is True
    assert "growvia_refresh_token" in reg.cookies
    assert len(outbox.sent) == 1
    assert outbox.sent[0].kind == "email_verification"

    # Duplicate email & duplicate username rejected
    dup_email = await client.post("/api/v1/auth/register", json={**payload, "username": "other_u"})
    assert dup_email.status_code == 409
    dup_user = await client.post(
        "/api/v1/auth/register", json={**payload, "email": "other@smail.iitm.ac.in"}
    )
    assert dup_user.status_code == 409

    # Wrong password rejected without leaking account existence
    bad_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "ananya@smail.iitm.ac.in", "password": "WrongPassword!999"},
    )
    assert bad_login.status_code == 401
    assert bad_login.json()["error"]["message"] == "Invalid email or password."

    # Correct password succeeds
    ok_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "ananya@smail.iitm.ac.in", "password": "StrongGrowviaPass!2026"},
    )
    assert ok_login.status_code == 200
    assert ok_login.json()["access_token"]


@pytest.mark.asyncio
async def test_email_verification_and_password_reset_revokes_sessions(
    client: AsyncClient,
    outbox: InMemoryOutboxEmailService,
) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Rohan Verma",
            "username": "rohan_nit",
            "email": "rohan@nitt.edu",
            "password": "InitialPassword#2026",
        },
    )
    assert reg.status_code == 201
    initial_refresh_cookie = reg.cookies.get("growvia_refresh_token")
    assert initial_refresh_cookie

    verify_token = outbox.sent[-1].token
    verify_res = await client.post("/api/v1/auth/verify-email", json={"token": verify_token})
    assert verify_res.status_code == 200
    assert verify_res.json()["email_verified"] is True

    # Single-use token cannot be replayed
    replay = await client.post("/api/v1/auth/verify-email", json={"token": verify_token})
    assert replay.status_code == 400

    # Forgot password returns anti-enumeration message for both existing and unknown emails
    unknown_fp = await client.post(
        "/api/v1/auth/forgot-password", json={"email": "nobody@unknown.edu"}
    )
    assert unknown_fp.status_code == 200
    known_fp = await client.post("/api/v1/auth/forgot-password", json={"email": "rohan@nitt.edu"})
    assert known_fp.status_code == 200
    assert unknown_fp.json()["message"] == known_fp.json()["message"]

    reset_token = outbox.sent[-1].token
    reset_res = await client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_token, "new_password": "BrandNewPassword#2026"},
    )
    assert reset_res.status_code == 200

    # Existing refresh token must now be revoked
    client.cookies.set("growvia_refresh_token", initial_refresh_cookie)
    revoked_refresh = await client.post("/api/v1/auth/refresh")
    assert revoked_refresh.status_code == 401

    # Old password fails, new password succeeds
    old_pw = await client.post(
        "/api/v1/auth/login",
        json={"email": "rohan@nitt.edu", "password": "InitialPassword#2026"},
    )
    assert old_pw.status_code == 401
    new_pw = await client.post(
        "/api/v1/auth/login",
        json={"email": "rohan@nitt.edu", "password": "BrandNewPassword#2026"},
    )
    assert new_pw.status_code == 200


@pytest.mark.asyncio
async def test_refresh_rotation_reuse_detection_and_logout(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
    outbox: InMemoryOutboxEmailService,
) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Meera Nair",
            "username": "meera_cet",
            "email": "meera@cet.ac.in",
            "password": "MeeraPassword#2026",
        },
    )
    token1 = reg.cookies.get("growvia_refresh_token")
    access1 = reg.json()["access_token"]
    assert token1

    # Rotate once -> token2 issued
    client.cookies.set("growvia_refresh_token", token1)
    rot1 = await client.post("/api/v1/auth/refresh")
    assert rot1.status_code == 200
    token2 = rot1.cookies.get("growvia_refresh_token")
    assert token2 and token2 != token1

    # Replay stale token1 -> reuse detected -> entire family revoked (token2 also stops working!)
    client.cookies.set("growvia_refresh_token", token1)
    reuse = await client.post("/api/v1/auth/refresh")
    assert reuse.status_code == 401

    client.cookies.set("growvia_refresh_token", token2)
    after_reuse = await client.post("/api/v1/auth/refresh")
    assert after_reuse.status_code == 401

    # Fresh login, list sessions, revoke logout
    client.cookies.clear()
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": "meera@cet.ac.in", "password": "MeeraPassword#2026"},
    )
    access2 = login_res.json()["access_token"]
    token3 = login_res.cookies.get("growvia_refresh_token")
    assert token3

    sessions_res = await client.get(
        "/api/v1/auth/sessions",
        headers={"Authorization": f"Bearer {access2}"},
    )
    assert sessions_res.status_code == 200
    assert len(sessions_res.json()) == 1
    assert sessions_res.json()[0]["is_current"] is True

    logout_res = await client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {access2}"},
    )
    assert logout_res.status_code == 200

    # Access token JTI denied after logout
    post_logout_me = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {access2}"},
    )
    assert post_logout_me.status_code == 401

    # Refresh token revoked after logout
    client.cookies.clear()
    client.cookies.set("growvia_refresh_token", token3)
    post_logout_refresh = await client.post("/api/v1/auth/refresh")
    assert post_logout_refresh.status_code == 401

    # Expired refresh token rejected
    async with db_session_factory() as db:
        stmt = select(User).where(User.email == "meera@cet.ac.in")
        user_row = (await db.execute(stmt)).scalar_one()
        expired_raw = "expired_refresh_token_value_1234567890"
        from app.core.security import hash_token

        db.add(
            RefreshToken(
                user_id=user_row.id,
                token_family_id=uuid.uuid4(),
                token_hash=hash_token(expired_raw),
                expires_at=datetime.now(UTC) - timedelta(minutes=5),
            )
        )
        await db.commit()
    client.cookies.set("growvia_refresh_token", expired_raw)
    exp_res = await client.post("/api/v1/auth/refresh")
    assert exp_res.status_code == 401

    # Expired access JWT rejected
    settings = get_settings()
    expired_jwt = jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "role": "student",
            "jti": str(uuid.uuid4()),
            "type": "access",
            "iat": datetime.now(UTC) - timedelta(hours=2),
            "exp": datetime.now(UTC) - timedelta(hours=1),
        },
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    expired_me = await client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {expired_jwt}"}
    )
    assert expired_me.status_code == 401
    assert access1  # ensure used


@pytest.mark.asyncio
async def test_google_oauth_register_login_and_secure_linking(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    private_key, public_key = _generate_rsa_pair()
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-google-client-id.apps.googleusercontent.com")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "test-google-secret")
    get_settings.cache_clear()

    # Point JWKS verification to our RSA test public key
    monkeypatch.setattr(
        "app.services.google_oauth_service._get_jwk_client",
        lambda: SimpleNamespace(
            get_signing_key_from_jwt=lambda _tok: SimpleNamespace(key=public_key)
        ),
    )

    def _mint_google_id_token(
        *,
        sub: str,
        email: str,
        email_verified: bool,
        nonce: str,
        name: str = "Kavya Rao",
    ) -> str:
        now = datetime.now(UTC)
        return jwt.encode(
            {
                "iss": "https://accounts.google.com",
                "aud": "test-google-client-id.apps.googleusercontent.com",
                "sub": sub,
                "email": email,
                "email_verified": email_verified,
                "name": name,
                "picture": "https://example.com/avatar.png",
                "nonce": nonce,
                "iat": now,
                "exp": now + timedelta(minutes=10),
            },
            private_key,
            algorithm="RS256",
        )

    async def _run_google_flow(
        *, sub: str, email: str, email_verified: bool = True, link_access_token: str | None = None
    ):
        if link_access_token:
            init = await client.post(
                "/api/v1/auth/google/link-url",
                headers={"Authorization": f"Bearer {link_access_token}"},
            )
            assert init.status_code == 200
            auth_url = init.json()["authorization_url"]
        else:
            init = await client.get("/api/v1/auth/google/login", follow_redirects=False)
            assert init.status_code == 302
            auth_url = init.headers["location"]

        qs = parse_qs(urlparse(auth_url).query)
        state = qs["state"][0]
        nonce = qs["nonce"][0]
        assert qs["code_challenge_method"][0] == "S256"
        assert "openid" in qs["scope"][0]

        id_token = _mint_google_id_token(
            sub=sub, email=email, email_verified=email_verified, nonce=nonce
        )

        async def _fake_exchange(self, code: str, code_verifier: str):  # noqa: ARG001
            return {"id_token": id_token, "access_token": "unused"}

        monkeypatch.setattr(
            "app.services.google_oauth_service.GoogleOAuthService.exchange_code_for_tokens",
            _fake_exchange,
        )

        return await client.get(
            f"/api/v1/auth/google/callback?code=auth_code_123&state={state}",
            follow_redirects=False,
        )

    # 1. Google registration (brand new user)
    cb1 = await _run_google_flow(sub="google-sub-001", email="kavya@bits-pilani.ac.in")
    assert cb1.status_code == 302
    assert "/auth/google/callback" in cb1.headers["location"]
    assert "next=%2Fonboarding" in cb1.headers["location"]
    assert "growvia_refresh_token" in cb1.cookies

    ref1 = await client.post("/api/v1/auth/refresh")
    assert ref1.status_code == 200
    assert ref1.json()["user"]["google_linked"] is True
    assert ref1.json()["user"]["email_verified"] is True

    # 2. Subsequent Google login with same subject
    client.cookies.clear()
    cb2 = await _run_google_flow(sub="google-sub-001", email="kavya@bits-pilani.ac.in")
    assert cb2.status_code == 302
    assert "growvia_refresh_token" in cb2.cookies

    # 3. Unverified Google email must be rejected
    client.cookies.clear()
    cb_unverified = await _run_google_flow(
        sub="google-sub-unv", email="unverified@gmail.com", email_verified=False
    )
    assert cb_unverified.status_code == 302
    assert "oauth_error=" in cb_unverified.headers["location"]

    # 4. Existing UNVERIFIED local password account must NOT auto-link (prevents account takeover)
    async with db_session_factory() as db:
        db.add(
            User(
                email="victim@college.ac.in",
                username="victim_user",
                full_name="Victim Student",
                password_hash=hash_password("VictimSecret#2026"),
                email_verified=False,
                role=UserRole.STUDENT.value,
            )
        )
        await db.commit()

    client.cookies.clear()
    cb_takeover_guard = await _run_google_flow(
        sub="google-sub-victim", email="victim@college.ac.in", email_verified=True
    )
    assert cb_takeover_guard.status_code == 302
    assert "link_token=" in cb_takeover_guard.headers["location"]
    assert "growvia_refresh_token" not in cb_takeover_guard.cookies

    link_token = parse_qs(urlparse(cb_takeover_guard.headers["location"]).query)["link_token"][0]
    # Wrong password fails link confirmation
    bad_link = await client.post(
        "/api/v1/auth/google/confirm-link",
        json={"link_token": link_token, "password": "AttackerGuessPassword"},
    )
    assert bad_link.status_code == 401

    # Re-trigger link token and confirm with real password
    cb_takeover_guard2 = await _run_google_flow(
        sub="google-sub-victim", email="victim@college.ac.in", email_verified=True
    )
    link_token2 = parse_qs(urlparse(cb_takeover_guard2.headers["location"]).query)["link_token"][0]
    ok_link = await client.post(
        "/api/v1/auth/google/confirm-link",
        json={"link_token": link_token2, "password": "VictimSecret#2026"},
    )
    assert ok_link.status_code == 200
    assert ok_link.json()["user"]["google_linked"] is True
    assert ok_link.json()["user"]["email_verified"] is True

    get_settings.cache_clear()


@pytest.mark.asyncio
async def test_role_based_authorization_and_login_rate_limit(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],
    outbox: InMemoryOutboxEmailService,
) -> None:
    reset_memory_rate_limits()
    # Unauthenticated protected routes
    assert (await client.get("/api/v1/auth/me")).status_code == 401
    assert (await client.get("/api/v1/admin/overview")).status_code == 401
    assert (await client.patch("/api/v1/users/me", json={"bio": "Hi"})).status_code == 401

    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Student User",
            "username": "student_rbac",
            "email": "student@college.edu",
            "password": "StudentPassword#2026",
        },
    )
    student_token = reg.json()["access_token"]

    # Student forbidden from admin endpoint
    forbidden = await client.get(
        "/api/v1/admin/overview",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert forbidden.status_code == 403

    # Promote user to admin in DB and verify access
    async with db_session_factory() as db:
        u = (await db.execute(select(User).where(User.email == "student@college.edu"))).scalar_one()
        u.role = UserRole.ADMIN.value
        await db.commit()

    admin_ok = await client.get(
        "/api/v1/admin/overview",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert admin_ok.status_code == 200
    assert admin_ok.json()["total_users"] == 1

    # Login rate limit enforced after threshold
    settings = get_settings()
    for _ in range(settings.RATE_LIMIT_LOGIN_PER_MINUTE):
        res = await client.post(
            "/api/v1/auth/login",
            json={"email": "student@college.edu", "password": "wrong"},
        )
        assert res.status_code == 401
    throttled = await client.post(
        "/api/v1/auth/login",
        json={"email": "student@college.edu", "password": "wrong"},
    )
    assert throttled.status_code == 429
    assert AuthToken and AuthTokenPurpose  # imported cleanly
