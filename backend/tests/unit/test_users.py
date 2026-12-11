from collections.abc import AsyncIterator
from datetime import UTC, datetime

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.auth.passwords import verify_password
from app.db import users
from app.db.base import Base, UTCDateTime
from app.db.models import Role, User

PASSWORD = "a long enough password"


@pytest.fixture
async def session() -> AsyncIterator[AsyncSession]:
    engine = create_async_engine("sqlite+aiosqlite://")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with async_sessionmaker(engine, expire_on_commit=False)() as s:
        yield s
    await engine.dispose()


async def test_create_user_defaults_to_active_regular_user(session: AsyncSession) -> None:
    user = await users.create_user(session, "  Ana@Example.COM ", PASSWORD)
    assert user.email == "ana@example.com"
    assert user.role == Role.USER
    assert user.is_active
    assert not user.is_admin
    assert user.last_login_at is None
    assert user.created_at.tzinfo is not None
    assert verify_password(user.password_hash, PASSWORD)


async def test_admin_role(session: AsyncSession) -> None:
    admin = await users.create_user(session, "boss@example.com", PASSWORD, Role.ADMIN)
    assert admin.is_admin
    admin.is_active = False
    assert not admin.is_admin  # a disabled admin has no access


async def test_email_is_unique_ignoring_case(session: AsyncSession) -> None:
    await users.create_user(session, "ana@example.com", PASSWORD)
    with pytest.raises(users.UserError, match="already exists"):
        await users.create_user(session, "ANA@example.com", PASSWORD)
    # The failed insert rolled back, so the session is still usable.
    assert await users.get_by_email(session, "ana@example.com") is not None


@pytest.mark.parametrize("email", ["", "no-at-sign", "a" * 260 + "@x.com"])
async def test_rejects_bad_email(session: AsyncSession, email: str) -> None:
    with pytest.raises(users.UserError, match="email"):
        await users.create_user(session, email, PASSWORD)


async def test_rejects_short_password(session: AsyncSession) -> None:
    with pytest.raises(users.UserError, match="at least"):
        await users.create_user(session, "ana@example.com", "short")
    assert await users.get_by_email(session, "ana@example.com") is None


async def test_get_by_email(session: AsyncSession) -> None:
    created = await users.create_user(session, "ana@example.com", PASSWORD)
    found = await users.get_by_email(session, " ANA@example.com")
    assert found is not None
    assert found.id == created.id
    assert await users.get_by_email(session, "other@example.com") is None


async def test_set_password(session: AsyncSession) -> None:
    user = await users.create_user(session, "ana@example.com", PASSWORD)
    await users.set_password(session, user, "another long password")
    assert verify_password(user.password_hash, "another long password")
    assert not verify_password(user.password_hash, PASSWORD)
    with pytest.raises(users.UserError):
        await users.set_password(session, user, "short")


async def test_datetimes_round_trip_as_utc(session: AsyncSession) -> None:
    user = await users.create_user(session, "ana@example.com", PASSWORD)
    when = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)
    user.last_login_at = when
    await session.commit()
    user_id = user.id
    session.expire_all()
    loaded = await session.get(User, user_id)
    assert loaded is not None
    assert loaded.last_login_at == when


def test_utc_datetime_refuses_naive_values() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        UTCDateTime().process_bind_param(datetime(2026, 12, 10), None)  # type: ignore[arg-type]
