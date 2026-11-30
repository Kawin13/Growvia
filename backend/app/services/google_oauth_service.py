"""Official Google OAuth 2.0 / OpenID Connect client with PKCE, state, and ID token verification."""
import base64
import hashlib
import json
import logging
import secrets
import time
import uuid
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlencode

import httpx
import jwt

from app.core.config import get_settings
from app.core.exceptions import ServiceUnavailableError, UnauthorizedError
from app.core.redis import init_redis

logger = logging.getLogger("growvia.oauth.google")

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_JWKS_URL = "https://www.googleapis.com/oauth2/v3/certs"
GOOGLE_ISSUERS = ("https://accounts.google.com", "accounts.google.com")

_memory_oauth_states: dict[str, tuple[float, dict[str, Any]]] = {}
_jwk_client: jwt.PyJWKClient | None = None


def _get_jwk_client() -> jwt.PyJWKClient:
    global _jwk_client
    if _jwk_client is None:
        _jwk_client = jwt.PyJWKClient(GOOGLE_JWKS_URL, cache_keys=True, lifespan=3600)
    return _jwk_client


def _pkce_challenge(code_verifier: str) -> str:
    digest = hashlib.sha256(code_verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


@dataclass(frozen=True)
class GoogleIdentity:
    """Verified identity claims extracted from Google's signed OIDC ID token."""

    sub: str
    email: str
    email_verified: bool
    name: str
    picture: str | None = None


class GoogleOAuthService:
    """Handles authorization URL construction, code exchange, and OIDC ID token validation."""

    async def create_authorization_request(
        self, link_user_id: uuid.UUID | None = None
    ) -> tuple[str, str]:
        """Generate Google authorization URL + state token stored with PKCE & nonce."""
        settings = get_settings()
        if not settings.GOOGLE_CLIENT_ID or not settings.GOOGLE_CLIENT_SECRET:
            raise ServiceUnavailableError(
                "Google OAuth is not configured. Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET."
            )

        state = secrets.token_urlsafe(32)
        nonce = secrets.token_urlsafe(32)
        code_verifier = secrets.token_urlsafe(64)
        code_challenge = _pkce_challenge(code_verifier)

        payload = {
            "nonce": nonce,
            "code_verifier": code_verifier,
            "link_user_id": str(link_user_id) if link_user_id else None,
        }
        await self._save_state(state, payload, settings.OAUTH_STATE_EXPIRE_SECONDS)

        query = urlencode(
            {
                "client_id": settings.GOOGLE_CLIENT_ID,
                "redirect_uri": settings.GOOGLE_REDIRECT_URI,
                "response_type": "code",
                "scope": "openid email profile",
                "state": state,
                "nonce": nonce,
                "code_challenge": code_challenge,
                "code_challenge_method": "S256",
                "access_type": "online",
                "prompt": "select_account",
            }
        )
        return f"{GOOGLE_AUTH_URL}?{query}", state

    async def consume_state(self, state: str) -> dict[str, Any]:
        """Atomically consume OAuth state to enforce single-use CSRF protection."""
        if not state:
            raise UnauthorizedError("Missing OAuth state parameter.")

        try:
            redis = await init_redis()
            key = f"oauth_state:{state}"
            raw = await redis.getdel(key)
            if raw is None:
                raise UnauthorizedError("Invalid or expired OAuth state.")
            return json.loads(raw)
        except UnauthorizedError:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.debug("redis_oauth_state_fallback", extra={"error": str(exc)})

        entry = _memory_oauth_states.pop(state, None)
        if entry is None:
            raise UnauthorizedError("Invalid or expired OAuth state.")
        expires_at, payload = entry
        if time.monotonic() > expires_at:
            raise UnauthorizedError("OAuth state expired.")
        return payload

    async def exchange_code_for_tokens(
        self, code: str, code_verifier: str
    ) -> dict[str, Any]:
        """Exchange authorization code + PKCE verifier directly with Google token endpoint."""
        settings = get_settings()
        if not settings.GOOGLE_CLIENT_ID or not settings.GOOGLE_CLIENT_SECRET:
            raise ServiceUnavailableError("Google OAuth credentials are not configured.")

        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                GOOGLE_TOKEN_URL,
                data={
                    "client_id": settings.GOOGLE_CLIENT_ID,
                    "client_secret": settings.GOOGLE_CLIENT_SECRET,
                    "code": code,
                    "code_verifier": code_verifier,
                    "grant_type": "authorization_code",
                    "redirect_uri": settings.GOOGLE_REDIRECT_URI,
                },
            )
        if resp.status_code != 200:
            logger.warning("google_token_exchange_failed", extra={"status": resp.status_code})
            raise UnauthorizedError("Google authorization code exchange failed.")
        return resp.json()

    def verify_id_token(self, id_token: str, expected_nonce: str) -> GoogleIdentity:
        """Validate Google OIDC ID token signature, issuer, audience, expiry, and nonce."""
        settings = get_settings()
        try:
            signing_key = _get_jwk_client().get_signing_key_from_jwt(id_token)
            claims = jwt.decode(
                id_token,
                signing_key.key,
                algorithms=["RS256"],
                audience=settings.GOOGLE_CLIENT_ID,
                options={"require": ["exp", "iat", "iss", "aud", "sub"]},
            )
        except jwt.PyJWTError as exc:
            logger.warning("google_id_token_invalid", extra={"error": str(exc)})
            raise UnauthorizedError("Invalid Google ID token.") from exc

        if claims.get("iss") not in GOOGLE_ISSUERS:
            raise UnauthorizedError("Invalid Google ID token issuer.")
        if claims.get("nonce") != expected_nonce:
            raise UnauthorizedError("Invalid Google ID token nonce.")

        email = str(claims.get("email") or "").strip().lower()
        if not email:
            raise UnauthorizedError("Google account did not provide an email address.")

        return GoogleIdentity(
            sub=str(claims["sub"]),
            email=email,
            email_verified=bool(claims.get("email_verified") is True),
            name=str(claims.get("name") or email.split("@")[0]).strip(),
            picture=str(claims["picture"]) if claims.get("picture") else None,
        )

    async def _save_state(
        self, state: str, payload: dict[str, Any], ttl_seconds: int
    ) -> None:
        try:
            redis = await init_redis()
            await redis.setex(f"oauth_state:{state}", ttl_seconds, json.dumps(payload))
            return
        except Exception as exc:  # noqa: BLE001
            logger.debug("redis_oauth_state_save_fallback", extra={"error": str(exc)})

        _memory_oauth_states[state] = (time.monotonic() + ttl_seconds, payload)
