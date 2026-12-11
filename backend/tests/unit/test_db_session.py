from collections.abc import Iterator

import pytest

from app.config import get_settings
from app.db.session import (
    DatabaseNotConfiguredError,
    async_url,
    get_engine,
)


@pytest.fixture(autouse=True)
def _fresh_engine() -> Iterator[None]:
    get_settings.cache_clear()
    get_engine.cache_clear()
    yield
    get_settings.cache_clear()
    get_engine.cache_clear()


def test_async_url_adds_the_async_driver() -> None:
    assert async_url("mysql://u:p@db:3306/x") == "mysql+aiomysql://u:p@db:3306/x"
    assert async_url("mysql+aiomysql://u:p@db/x") == "mysql+aiomysql://u:p@db/x"
    assert async_url("sqlite+aiosqlite://") == "sqlite+aiosqlite://"


def test_engine_needs_a_database_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(DatabaseNotConfiguredError):
        get_engine()
