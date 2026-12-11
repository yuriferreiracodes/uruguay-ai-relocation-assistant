from collections.abc import AsyncIterator
from functools import lru_cache

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.config import get_settings


class DatabaseNotConfiguredError(RuntimeError):
    """DATABASE_URL is not set. The app itself runs without a database."""


def async_url(url: str) -> str:
    """Accept the plain mysql:// URL most hosts hand out, and use the async driver."""
    return url.replace("mysql://", "mysql+aiomysql://", 1) if url.startswith("mysql://") else url


@lru_cache
def get_engine() -> AsyncEngine:
    url = get_settings().database_url
    if not url:
        raise DatabaseNotConfiguredError("DATABASE_URL is not set.")
    # pool_pre_ping: MySQL closes idle connections, so test one before handing it out.
    return create_async_engine(async_url(url), pool_pre_ping=True, pool_recycle=1800)


def get_sessionmaker() -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(get_engine(), expire_on_commit=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency: one session per request."""
    async with get_sessionmaker()() as session:
        yield session
