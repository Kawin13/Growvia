"""Tests for Supabase Auth ES256 JWKS verification, profile sync, and RBAC."""
import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.core.supabase_auth import clear_supabase_jwk_cache


def _generate_es256_pair():
    private_key = ec.generate_private_key(ec.SECP256R1())
    return private_key, private_key.public_key()


@pytest.mark.asyncio
async def test_supabase_jwks_verification_profile_sync_and_rbac(
    client: AsyncClient,
    db_session_factory: async_sessionmaker[AsyncSession],  # noqa: ARG001
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    private_key, public_key = _generate_es256_pair()
    project_url = "https://exampleproj.supabase.co"
    monkeypatch.setenv("SUPABASE_URL", project_url)
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "sb_publishable_test")
    get_settings.cache_clear()
    clear_supabase_jwk_cache()

    monkeypatch.setattr(
        "app.core.supabase_auth._get_supabase_jwk_client",
        lambda _url: SimpleNamespace(
            get_signing_key_from_jwt=lambda _tok: SimpleNamespace(key=public_key)
        ),
    )

    def _mint_supabase_jwt(
        *,
        sub: str,
        email: str,
        app_metadata: dict | None = None,
        user_metadata: dict | None = None,
        issuer: str = f"{project_url}/auth/v1",
        audience: str = "authenticated",
        exp_delta: timedelta = timedelta(minutes=30),
        iat_delta: timedelta = timedelta(seconds=0),
    ) -> str:
        now = datetime.now(UTC)
        return jwt.encode(
            {
                "iss": issuer,
                "aud": audience,
                "sub": sub,
                "email": email,
                "role": "authenticated",
                "app_metadata": app_metadata or {"provider": "google", "providers": ["google"]},
                "user_metadata": user_metadata
                or {
                    "full_name": "Diya Menon",
                    "avatar_url": "https://example.com/diya.png",
                    "email_verified": True,
                },
                "iat": now + iat_delta,
                "exp": now + exp_delta,
            },
            private_key,
            algorithm="ES256",
        )

    uid = str(uuid.uuid4())
    # Even if user_metadata tries to spoof role='admin', backend MUST ignore it
    student_jwt = _mint_supabase_jwt(
        sub=uid,
        email="diya@nitk.edu.in",
        user_metadata={
            "full_name": "Diya Menon",
            "role": "admin",
            "email_verified": True,
        },
    )

    me_res = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {student_jwt}"},
    )
    assert me_res.status_code == 200
    profile = me_res.json()
    assert profile["id"] == uid
    assert profile["email"] == "diya@nitk.edu.in"
    assert profile["role"] == "student"
    assert profile["google_linked"] is True
    assert profile["email_verified"] is True

    # Student can update own onboarding fields
    patch_res = await client.patch(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {student_jwt}"},
        json={
            "college_name": "NIT Surathkal",
            "degree": "B.Tech",
            "branch": "IT",
            "graduation_year": 2027,
            "onboarding_completed": True,
        },
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["college_name"] == "NIT Surathkal"
    assert patch_res.json()["onboarding_completed"] is True

    # Student cannot access admin endpoint
    forbidden = await client.get(
        "/api/v1/admin/overview",
        headers={"Authorization": f"Bearer {student_jwt}"},
    )
    assert forbidden.status_code == 403

    # Admin claim in app_metadata allows admin overview
    admin_uid = str(uuid.uuid4())
    admin_jwt = _mint_supabase_jwt(
        sub=admin_uid,
        email="admin@growvia.in",
        app_metadata={"provider": "email", "providers": ["email"], "role": "admin"},
    )
    admin_ok = await client.get(
        "/api/v1/admin/overview",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert admin_ok.status_code == 200
    assert admin_ok.json()["total_users"] == 2

    # Wrong issuer, wrong audience, and expired tokens rejected
    bad_iss = _mint_supabase_jwt(sub=uid, email="diya@nitk.edu.in", issuer="https://evil.co")
    assert (
        await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {bad_iss}"})
    ).status_code == 401

    bad_aud = _mint_supabase_jwt(sub=uid, email="diya@nitk.edu.in", audience="wrong-aud")
    assert (
        await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {bad_aud}"})
    ).status_code == 401

    expired = _mint_supabase_jwt(
        sub=uid, email="diya@nitk.edu.in", exp_delta=timedelta(minutes=-5)
    )
    assert (
        await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired}"})
    ).status_code == 401

    # Minor server clock skew (+5s iat ahead) is tolerated cleanly
    skewed_iat = _mint_supabase_jwt(
        sub=uid, email="diya@nitk.edu.in", iat_delta=timedelta(seconds=5)
    )
    assert (
        await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {skewed_iat}"})
    ).status_code == 200

    get_settings.cache_clear()
    clear_supabase_jwk_cache()
