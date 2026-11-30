"""Pytest fixtures for Growvia backend smoke and auth integration tests."""
import os
import time
from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.config import get_settings
from app.core.database import Base, get_db
from app.core.rate_limit import reset_memory_rate_limits
from app.main import create_app
from app.services.email_service import EmailService


class CapturedEmail:
    def __init__(self, to_email: str, full_name: str, token: str, kind: str) -> None:
        self.to_email = to_email
        self.full_name = full_name
        self.token = token
        self.kind = kind


class InMemoryOutboxEmailService(EmailService):
    """Captures outgoing verification/reset tokens during tests."""

    def __init__(self) -> None:
        self.sent: list[CapturedEmail] = []

    async def send_verification_email(
        self, to_email: str, full_name: str, token: str
    ) -> None:
        self.sent.append(CapturedEmail(to_email, full_name, token, "email_verification"))

    async def send_password_reset_email(
        self, to_email: str, full_name: str, token: str
    ) -> None:
        self.sent.append(CapturedEmail(to_email, full_name, token, "password_reset"))


class InMemoryAsyncRedis:
    """Fast async Redis double for isolated unit/integration tests."""

    def __init__(self) -> None:
        self._store: dict[str, tuple[str, float | None]] = {}

    def _prune(self, key: str) -> None:
        item = self._store.get(key)
        if item is not None and item[1] is not None and time.monotonic() > item[1]:
            self._store.pop(key, None)

    async def setex(self, key: str, ttl: int, value: str) -> bool:
        self._store[key] = (value, time.monotonic() + ttl)
        return True

    async def getdel(self, key: str) -> str | None:
        self._prune(key)
        item = self._store.pop(key, None)
        return item[0] if item is not None else None

    async def exists(self, key: str) -> int:
        self._prune(key)
        return 1 if key in self._store else 0

    async def incr(self, key: str) -> int:
        self._prune(key)
        current = self._store.get(key)
        next_val = (int(current[0]) if current else 0) + 1
        exp = current[1] if current else None
        self._store[key] = (str(next_val), exp)
        return next_val

    async def expire(self, key: str, ttl: int) -> bool:
        self._prune(key)
        current = self._store.get(key)
        if current is None:
            return False
        self._store[key] = (current[0], time.monotonic() + ttl)
        return True

    async def ttl(self, key: str) -> int:
        self._prune(key)
        current = self._store.get(key)
        if current is None or current[1] is None:
            return -1
        return max(int(current[1] - time.monotonic()), 1)


@pytest.fixture
def outbox(monkeypatch: pytest.MonkeyPatch) -> InMemoryOutboxEmailService:
    service = InMemoryOutboxEmailService()
    monkeypatch.setattr("app.services.auth_service.EmailService", lambda: service)
    return service


@pytest.fixture
def test_redis(monkeypatch: pytest.MonkeyPatch) -> InMemoryAsyncRedis:
    fake = InMemoryAsyncRedis()

    async def _init_fake_redis():
        return fake

    monkeypatch.setattr("app.api.deps.init_redis", _init_fake_redis)
    monkeypatch.setattr("app.api.v1.endpoints.auth.init_redis", _init_fake_redis)
    monkeypatch.setattr("app.core.rate_limit.init_redis", _init_fake_redis)
    monkeypatch.setattr("app.services.google_oauth_service.init_redis", _init_fake_redis)
    monkeypatch.setattr("app.services.messaging_service.init_redis", _init_fake_redis)
    return fake


@pytest.fixture
async def db_session_factory() -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    test_db_url = os.getenv("TEST_DATABASE_URL")
    if test_db_url:
        engine = create_async_engine(test_db_url, echo=False)
    else:
        engine = create_async_engine(
            "sqlite+aiosqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    try:
        yield factory
    finally:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
        await engine.dispose()


@pytest.fixture
def app_instance(
    db_session_factory: async_sessionmaker[AsyncSession],
    test_redis: InMemoryAsyncRedis,  # noqa: ARG001
    monkeypatch: pytest.MonkeyPatch,
):
    """Return a FastAPI instance bound to the isolated test DB and Redis."""
    monkeypatch.setenv("SUPABASE_URL", "")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "")
    get_settings.cache_clear()
    reset_memory_rate_limits()
    from app.services.messaging_service import reset_ws_rate_limits

    reset_ws_rate_limits()
    app = create_app()

    async def override_get_db() -> AsyncIterator[AsyncSession]:
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    return app


@pytest.fixture
async def client(app_instance) -> AsyncIterator[AsyncClient]:
    """Async HTTPX client bound to FastAPI ASGI app."""
    transport = ASGITransport(app=app_instance)
    async with AsyncClient(transport=transport, base_url="http://testserver") as async_client:
        yield async_client
