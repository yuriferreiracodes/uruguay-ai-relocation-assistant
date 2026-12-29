from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest
from sqlalchemy import create_engine

from app.admin.costs import CostsService
from app.api.admin import get_costs_service
from app.api.chat import get_chat_service
from app.auth import sessions
from app.config import get_settings
from app.db import users
from app.db.base import Base
from app.db.models import Role, User
from app.db.session import get_engine, get_sessionmaker
from app.main import create_app
from app.services.chat_service import ChatService
from tests.conftest import FakeLLM, FakeRetriever, openai_mock

ADMIN = {"email": "boss@example.com", "password": "a long enough password"}
MEMBER = {"email": "ana@example.com", "password": "another long password"}


@pytest.fixture
async def database(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[None]:
    """A SQLite file as DATABASE_URL, with one admin and one regular user."""
    url = f"sqlite+aiosqlite:///{tmp_path / 'test.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    get_settings.cache_clear()
    get_engine.cache_clear()
    sync = create_engine(url.replace("+aiosqlite", ""))
    Base.metadata.create_all(sync)
    sync.dispose()
    async with get_sessionmaker()() as session:
        await users.create_user(session, ADMIN["email"], ADMIN["password"], Role.ADMIN)
        await users.create_user(session, MEMBER["email"], MEMBER["password"])
    yield
    await get_engine().dispose()
    get_engine.cache_clear()


def make_client(service: CostsService | None = None) -> httpx.AsyncClient:
    app = create_app()
    costs = service or CostsService(get_settings(), httpx.AsyncClient(transport=openai_mock([])))
    app.dependency_overrides[get_costs_service] = lambda: costs
    chat = ChatService(get_settings(), FakeLLM(), FakeRetriever())  # type: ignore[arg-type]
    app.dependency_overrides[get_chat_service] = lambda: chat
    # https: production cookies are Secure, so they are only sent back over https.
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="https://test")


@pytest.fixture
async def client(admin_env: None, database: None) -> AsyncIterator[httpx.AsyncClient]:
    async with make_client() as c:
        yield c


async def sign_in(c: httpx.AsyncClient, credentials: dict[str, str] = ADMIN) -> httpx.Response:
    return await c.post("/api/admin/login", json=credentials)


async def _user(email: str) -> User:
    async with get_sessionmaker()() as session:
        user = await users.get_by_email(session, email)
    assert user is not None
    return user


# --- login and session ---


async def test_login_sets_a_safe_session_cookie(client: httpx.AsyncClient) -> None:
    r = await sign_in(client)
    assert r.status_code == 200
    assert r.json() == {"email": "boss@example.com"}
    cookie = r.headers["set-cookie"].lower()
    for flag in ("httponly", "secure", "samesite=strict", "path=/api/admin"):
        assert flag in cookie
    assert ADMIN["password"] not in r.text
    assert (await _user(ADMIN["email"])).last_login_at is not None


async def test_session_opens_the_panel(client: httpx.AsyncClient) -> None:
    assert (await client.get("/api/admin/costs")).status_code == 401
    await sign_in(client)
    assert (await client.get("/api/admin/me")).json() == {"email": "boss@example.com"}
    r = await client.get("/api/admin/costs?days=7")
    assert r.status_code == 200
    assert r.json()["period_days"] == 7
    assert "sk-admin" not in r.text


@pytest.mark.parametrize(
    "credentials",
    [
        {"email": "boss@example.com", "password": "wrong password!!"},
        {"email": "nobody@example.com", "password": "a long enough password"},
        MEMBER,  # right password, but not an admin
    ],
    ids=["wrong-password", "unknown-email", "not-admin"],
)
async def test_login_refused_with_one_message(
    client: httpx.AsyncClient, credentials: dict[str, str]
) -> None:
    r = await sign_in(client, credentials)
    assert r.status_code == 401
    assert r.json() == {"detail": "Invalid email or password."}
    assert "set-cookie" not in r.headers


async def test_email_is_case_insensitive(client: httpx.AsyncClient) -> None:
    r = await sign_in(client, {**ADMIN, "email": "  Boss@Example.COM "})
    assert r.status_code == 200


async def test_disabled_admin_loses_access_at_once(client: httpx.AsyncClient) -> None:
    await sign_in(client)
    async with get_sessionmaker()() as session:
        user = await users.get_by_email(session, ADMIN["email"])
        assert user is not None
        user.is_active = False
        await session.commit()
    assert (await client.get("/api/admin/costs")).status_code == 401
    assert (await sign_in(client)).status_code == 401


async def test_forged_cookie_is_refused(client: httpx.AsyncClient) -> None:
    admin = await _user(ADMIN["email"])
    _, expires, signature = sessions.create_token(admin.id).split(".")
    client.cookies.set(sessions.COOKIE_NAME, f"{admin.id + 1}.{expires}.{signature}")
    assert (await client.get("/api/admin/me")).status_code == 401


async def test_logout_ends_the_session(client: httpx.AsyncClient) -> None:
    await sign_in(client)
    r = await client.post("/api/admin/logout")
    assert r.status_code == 204
    assert sessions.COOKIE_NAME in r.headers["set-cookie"]
    assert (await client.get("/api/admin/costs")).status_code == 401


async def test_invalid_period_does_not_skip_the_login_check(client: httpx.AsyncClient) -> None:
    assert (await client.get("/api/admin/costs?days=10")).status_code == 401
    await sign_in(client)
    assert (await client.get("/api/admin/costs?days=10")).status_code == 422


# --- when the admin API exists ---


async def test_hidden_without_a_database(admin_env: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    get_settings.cache_clear()
    get_engine.cache_clear()
    async with make_client() as c:
        assert (await sign_in(c)).status_code == 404
        assert (await c.get("/api/admin/costs")).status_code == 404


async def test_hidden_in_production_without_a_session_secret(
    admin_env: None, database: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SESSION_SECRET")
    get_settings.cache_clear()
    async with make_client() as c:
        assert (await sign_in(c)).status_code == 404


async def test_development_cookie_works_over_http(
    admin_env: None, database: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.delenv("SESSION_SECRET")
    get_settings.cache_clear()
    async with make_client() as c:
        c.base_url = httpx.URL("http://test")
        r = await sign_in(c)
        assert "secure" not in r.headers["set-cookie"].lower()
        assert (await c.get("/api/admin/costs")).status_code == 200


# --- costs ---


async def test_provider_error(admin_env: None, database: None) -> None:
    failing = CostsService(get_settings(), httpx.AsyncClient(transport=openai_mock([], 401)))
    async with make_client(failing) as c:
        await sign_in(c)
        r = await c.get("/api/admin/costs")
        assert r.status_code == 502
        assert r.json() == {"detail": "Could not read usage from the provider."}


async def test_admin_requests_do_not_use_up_the_chat_limit(
    admin_env: None, database: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("RATE_LIMIT_REQUESTS", "2")
    get_settings.cache_clear()
    async with make_client() as c:
        for _ in range(3):
            await c.get("/api/admin/costs")
        r = await c.post("/api/chat", json={"language": "en", "message": "Uruguay?"})
        assert r.status_code == 200


async def test_login_is_rate_limited(
    admin_env: None, database: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("RATE_LIMIT_REQUESTS", "2")
    get_settings.cache_clear()
    async with make_client() as c:
        wrong = {**ADMIN, "password": "wrong password!!"}
        assert [(await sign_in(c, wrong)).status_code for _ in range(3)] == [401, 401, 429]
