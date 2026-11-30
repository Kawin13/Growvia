"""Security unit tests: Argon2id hashing, JWT lifecycle, and token hashing."""
import uuid

import pytest

from app.core.exceptions import UnauthorizedError
from app.core.security import (
    create_access_token,
    decode_access_token,
    generate_refresh_token,
    hash_password,
    hash_token,
    verify_password,
)


def test_argon2id_hash_and_verify() -> None:
    raw = "GrowviaStrongPass#2026"
    hashed = hash_password(raw)
    assert hashed.startswith("$argon2id$")
    assert verify_password(raw, hashed) is True
    assert verify_password("WrongPass#2026", hashed) is False


def test_jwt_access_token_roundtrip_and_tamper_rejection() -> None:
    user_id = uuid.uuid4()
    token, jti = create_access_token(user_id=user_id, role="student")
    claims = decode_access_token(token)

    assert claims["sub"] == str(user_id)
    assert claims["role"] == "student"
    assert claims["jti"] == jti
    assert claims["type"] == "access"

    with pytest.raises(UnauthorizedError):
        decode_access_token(token + "tampered")


def test_refresh_token_entropy_and_hash() -> None:
    t1 = generate_refresh_token()
    t2 = generate_refresh_token()
    assert t1 != t2
    assert len(t1) >= 48
    assert len(hash_token(t1)) == 64
    assert hash_token(t1) == hash_token(t1)
