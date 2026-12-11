from collections.abc import AsyncIterator

import httpx
import pytest

from app.admin.costs import CostsService
from app.api.admin import get_costs_service
from app.api.chat import get_chat_service
from app.config import get_settings
from app.main import create_app
from app.services.chat_service import ChatService
from tests.conftest import FakeLLM, FakeRetriever, openai_mock


async def make_client(service: CostsService) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app()
    app.dependency_overrides[get_costs_service] = lambda: service
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as c:
        yield c


AUTH = {"Authorization": "Bearer admin-secret"}


async def test_endpoint_hidden_without_admin_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    get_settings.cache_clear()
    async for c in make_client(CostsService(get_settings())):
        r = await c.get("/api/admin/costs", headers=AUTH)
        assert r.status_code == 404


async def test_development_opens_without_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.delenv("ADMIN_TOKEN", raising=False)
    get_settings.cache_clear()
    async for c in make_client(CostsService(get_settings())):
        r = await c.get("/api/admin/costs")
        assert r.status_code == 200
        assert r.json()["configured"] is False


async def test_development_with_token_still_requires_it(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("ADMIN_TOKEN", "admin-secret")
    get_settings.cache_clear()
    async for c in make_client(CostsService(get_settings())):
        assert (await c.get("/api/admin/costs")).status_code == 401


async def test_endpoint_rejects_wrong_token(admin_env: None) -> None:
    async for c in make_client(CostsService(get_settings())):
        assert (await c.get("/api/admin/costs")).status_code == 401
        r = await c.get("/api/admin/costs", headers={"Authorization": "Bearer wrong"})
        assert r.status_code == 401


async def test_endpoint_ok(admin_env: None) -> None:
    http = httpx.AsyncClient(transport=openai_mock([]))
    async for c in make_client(CostsService(get_settings(), http)):
        r = await c.get("/api/admin/costs", headers=AUTH)
        assert r.status_code == 200
        body = r.json()
        assert body["configured"] is True
        assert body["budget_usd"] == 10
        assert "sk-admin" not in r.text


async def test_endpoint_provider_error(admin_env: None) -> None:
    http = httpx.AsyncClient(transport=openai_mock([], status=401))
    async for c in make_client(CostsService(get_settings(), http)):
        r = await c.get("/api/admin/costs", headers=AUTH)
        assert r.status_code == 502
        assert r.json() == {"detail": "Could not read usage from the provider."}


async def test_endpoint_period(admin_env: None) -> None:
    http = httpx.AsyncClient(transport=openai_mock([]))
    async for c in make_client(CostsService(get_settings(), http)):
        r = await c.get("/api/admin/costs?days=7", headers=AUTH)
        assert r.status_code == 200
        assert r.json()["period_days"] == 7
        assert len(r.json()["days"]) == 7
        assert (await c.get("/api/admin/costs?days=10", headers=AUTH)).status_code == 422


async def test_admin_requests_do_not_use_up_the_chat_limit(
    admin_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("RATE_LIMIT_REQUESTS", "2")
    get_settings.cache_clear()
    app = create_app()
    app.dependency_overrides[get_costs_service] = lambda: CostsService(get_settings())
    chat = ChatService(get_settings(), FakeLLM(), FakeRetriever())  # type: ignore[arg-type]
    app.dependency_overrides[get_chat_service] = lambda: chat
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        for _ in range(3):
            await c.get("/api/admin/costs", headers=AUTH)
        r = await c.post("/api/chat", json={"language": "en", "message": "Uruguay?"})
        assert r.status_code == 200


async def test_unset_app_env_does_not_open_the_panel(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("APP_ENV", raising=False)
    monkeypatch.delenv("ADMIN_TOKEN", raising=False)
    get_settings.cache_clear()
    async for c in make_client(CostsService(get_settings())):
        assert (await c.get("/api/admin/costs")).status_code == 404


async def test_invalid_period_does_not_skip_the_token_check(admin_env: None) -> None:
    async for c in make_client(CostsService(get_settings())):
        assert (await c.get("/api/admin/costs?days=10")).status_code == 401
