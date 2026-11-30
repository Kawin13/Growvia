"""API smoke tests covering versioning, docs, health, CORS, headers, and error envelopes."""
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_liveness_endpoint_and_security_headers(client: AsyncClient) -> None:
    res = await client.get("/api/v1/health/live")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["service"] == "Growvia"
    assert "X-Request-ID" in res.headers
    assert res.headers.get("X-Content-Type-Options") == "nosniff"
    assert res.headers.get("X-Frame-Options") == "DENY"


@pytest.mark.asyncio
async def test_openapi_and_docs_load(client: AsyncClient) -> None:
    schema_res = await client.get("/api/v1/openapi.json")
    assert schema_res.status_code == 200
    schema = schema_res.json()
    assert schema["info"]["title"] == "Growvia API"
    assert "/api/v1/health/ready" in schema["paths"]
    assert "/api/v1/auth/register" in schema["paths"]
    assert "/api/v1/auth/login" in schema["paths"]

    docs_res = await client.get("/api/v1/docs")
    assert docs_res.status_code == 200
    assert "Swagger UI" in docs_res.text


@pytest.mark.asyncio
async def test_cors_restricted_to_configured_origins(client: AsyncClient) -> None:
    allowed = await client.options(
        "/api/v1/health/live",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert allowed.status_code == 200
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:5173"

    blocked = await client.options(
        "/api/v1/health/live",
        headers={
            "Origin": "https://evil.example.com",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert blocked.headers.get("access-control-allow-origin") is None


@pytest.mark.asyncio
async def test_validation_error_envelope(client: AsyncClient) -> None:
    res = await client.post(
        "/api/v1/auth/register",
        json={"email": "not-an-email", "username": "x", "password": "123"},
    )
    assert res.status_code == 422
    payload = res.json()
    assert payload["error"]["code"] == "VALIDATION_ERROR"
    assert "request_id" in payload["error"]
    assert len(payload["error"]["details"]["fields"]) >= 1


@pytest.mark.asyncio
async def test_protected_endpoint_requires_bearer_token(client: AsyncClient) -> None:
    res = await client.get("/api/v1/auth/me")
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "UNAUTHORIZED"
