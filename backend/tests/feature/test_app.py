from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest

from app.main import create_app


@pytest.fixture
async def spa_client(tmp_path: Path) -> AsyncIterator[httpx.AsyncClient]:
    static = tmp_path / "static"
    static.mkdir()
    (static / "index.html").write_text("<h1>app</h1>")
    (static / "logo.svg").write_text("<svg/>")
    (tmp_path / "secret.txt").write_text("do not serve")
    transport = httpx.ASGITransport(app=create_app(static_dir=static))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


async def test_serves_static_files_and_falls_back_to_index(spa_client: httpx.AsyncClient) -> None:
    assert (await spa_client.get("/logo.svg")).text == "<svg/>"
    assert (await spa_client.get("/")).text == "<h1>app</h1>"
    assert (await spa_client.get("/some/page")).text == "<h1>app</h1>"


async def test_files_outside_static_are_never_served(spa_client: httpx.AsyncClient) -> None:
    r = await spa_client.get("/%2E%2E/secret.txt")
    assert r.text == "<h1>app</h1>"


async def test_unexpected_error_hides_details() -> None:
    app = create_app()

    @app.get("/boom")
    async def _boom() -> None:  # pyright: ignore[reportUnusedFunction]
        raise RuntimeError("internal secret")

    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        r = await c.get("/boom")
    assert r.status_code == 500
    assert r.json() == {"detail": "Something went wrong."}
