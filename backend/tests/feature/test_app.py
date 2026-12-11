from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest

from app.main import create_app

INDEX = "<h1>app</h1>"


@pytest.fixture
async def spa_client(tmp_path: Path) -> AsyncIterator[httpx.AsyncClient]:
    static = tmp_path / "static"
    static.mkdir()
    (static / "index.html").write_text(INDEX)
    (static / "logo.svg").write_text("<svg/>")
    (tmp_path / "secret.txt").write_text("do not serve")

    transport = httpx.ASGITransport(app=create_app(static_dir=static))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("/logo.svg", "<svg/>"),
        ("/", INDEX),
        ("/some/page", INDEX),
        ("/%2E%2E/secret.txt", INDEX),
    ],
    ids=["static-file", "root", "spa-route", "path-traversal"],
)
async def test_serves_frontend(spa_client: httpx.AsyncClient, path: str, expected: str) -> None:
    assert (await spa_client.get(path)).text == expected


async def test_unexpected_error_hides_details(tmp_path: Path) -> None:
    # No frontend build here: a local backend/static would serve /boom as the SPA.
    app = create_app(static_dir=tmp_path)

    @app.get("/boom")
    async def _boom() -> None:  # pyright: ignore[reportUnusedFunction]
        raise RuntimeError("internal secret")

    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        r = await c.get("/boom")

    assert r.status_code == 500
    assert r.json() == {"detail": "Something went wrong."}
