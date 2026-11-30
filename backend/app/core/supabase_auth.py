"""Supabase Auth JWT verification via asymmetric JWKS (ES256/RS256) and health probe."""
import logging
import time
from typing import Any

import httpx
import jwt

from app.core.config import get_settings
from app.core.exceptions import UnauthorizedError

logger = logging.getLogger("growvia.supabase.auth")

_supabase_jwk_clients: dict[str, jwt.PyJWKClient] = {}


def _get_supabase_jwk_client(jwks_url: str) -> jwt.PyJWKClient:
    client = _supabase_jwk_clients.get(jwks_url)
    if client is None:
        client = jwt.PyJWKClient(jwks_url, cache_keys=True, lifespan=600)
        _supabase_jwk_clients[jwks_url] = client
    return client


def clear_supabase_jwk_cache() -> None:
    """Clear cached JWK clients (used in tests or key rotation)."""
    _supabase_jwk_clients.clear()


def verify_supabase_access_token(token: str) -> dict[str, Any]:
    """Verify a Supabase Auth JWT using the project's JWKS endpoint."""
    settings = get_settings()
    if not settings.SUPABASE_JWKS_URL or not settings.SUPABASE_JWT_ISSUER:
        raise UnauthorizedError("Supabase Auth is not configured.")

    try:
        jwk_client = _get_supabase_jwk_client(settings.SUPABASE_JWKS_URL)
        signing_key = jwk_client.get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            signing_key.key,
            algorithms=["ES256", "RS256"],
            audience=settings.SUPABASE_JWT_AUDIENCE,
            issuer=settings.SUPABASE_JWT_ISSUER,
            leeway=30,
            options={"require": ["exp", "iat", "iss", "aud", "sub"]},
        )
        return claims
    except jwt.PyJWTError as exc:
        logger.warning("supabase_jwt_invalid", extra={"error": str(exc)})
        raise UnauthorizedError("Invalid or expired Supabase session token.") from exc


async def check_supabase_auth_health() -> dict[str, str | float] | None:
    """Verify Supabase Auth JWKS/health endpoint reachability when configured."""
    settings = get_settings()
    if not settings.SUPABASE_URL:
        return None

    started = time.perf_counter()
    url = f"{settings.SUPABASE_URL.rstrip('/')}/auth/v1/health"
    headers = {}
    if settings.SUPABASE_PUBLISHABLE_KEY:
        headers["apikey"] = settings.SUPABASE_PUBLISHABLE_KEY

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(url, headers=headers)
        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        if resp.status_code == 200:
            return {"status": "ok", "latency_ms": latency_ms}
        return {
            "status": "error",
            "latency_ms": latency_ms,
            "detail": f"HTTP {resp.status_code}",
        }
    except Exception as exc:  # noqa: BLE001
        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        return {
            "status": "error",
            "latency_ms": latency_ms,
            "detail": f"{type(exc).__name__}: {exc}",
        }
