import asyncio
from pathlib import Path

import pytest
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from sqlalchemy import create_engine, inspect

from alembic import command
from app import cli
from app.auth.passwords import verify_password
from app.config import get_settings
from app.db import users
from app.db.base import Base
from app.db.models import Role, User
from app.db.session import get_engine, get_sessionmaker

ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"
PASSWORD = "a long enough password"

MP = pytest.MonkeyPatch
Capsys = pytest.CaptureFixture[str]


@pytest.fixture
def database(tmp_path: Path, monkeypatch: MP) -> str:
    """A migrated SQLite file, set as DATABASE_URL."""
    url = f"sqlite+aiosqlite:///{tmp_path / 'test.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.delenv("ADMIN_PASSWORD", raising=False)
    get_settings.cache_clear()
    get_engine.cache_clear()
    command.upgrade(Config(str(ALEMBIC_INI)), "head")
    return url


def _find(email: str) -> User | None:
    async def run() -> User | None:
        async with get_sessionmaker()() as session:
            return await users.get_by_email(session, email)

    return asyncio.run(run())


def test_migration_matches_the_models(database: str) -> None:
    engine = create_engine(database.replace("+aiosqlite", ""))
    with engine.connect() as conn:
        assert "users" in inspect(conn).get_table_names()
        assert compare_metadata(MigrationContext.configure(conn), Base.metadata) == []
    engine.dispose()


def test_migration_downgrades(database: str) -> None:
    command.downgrade(Config(str(ALEMBIC_INI)), "base")
    engine = create_engine(database.replace("+aiosqlite", ""))
    with engine.connect() as conn:
        assert "users" not in inspect(conn).get_table_names()
    engine.dispose()


def test_create_admin(database: str, monkeypatch: MP, capsys: Capsys) -> None:
    monkeypatch.setenv("ADMIN_PASSWORD", PASSWORD)
    assert cli.main(["create-admin", "Boss@Example.com"]) == 0
    assert "Created admin boss@example.com" in capsys.readouterr().out
    user = _find("boss@example.com")
    assert user is not None
    assert user.role == Role.ADMIN
    assert verify_password(user.password_hash, PASSWORD)
    # Never prints the password or its hash.
    assert PASSWORD not in capsys.readouterr().out


def test_create_user_and_duplicate(database: str, monkeypatch: MP, capsys: Capsys) -> None:
    monkeypatch.setenv("ADMIN_PASSWORD", PASSWORD)
    assert cli.main(["create-user", "ana@example.com"]) == 0
    user = _find("ana@example.com")
    assert user is not None
    assert user.role == Role.USER
    assert cli.main(["create-user", "ana@example.com"]) == 1
    assert "already exists" in capsys.readouterr().err


def test_reset_password(database: str, monkeypatch: MP, capsys: Capsys) -> None:
    monkeypatch.setenv("ADMIN_PASSWORD", PASSWORD)
    cli.main(["create-admin", "boss@example.com"])
    monkeypatch.setenv("ADMIN_PASSWORD", "a brand new password")
    assert cli.main(["reset-password", "boss@example.com"]) == 0
    user = _find("boss@example.com")
    assert user is not None
    assert verify_password(user.password_hash, "a brand new password")
    assert cli.main(["reset-password", "nobody@example.com"]) == 1
    assert "No user" in capsys.readouterr().err


def test_short_password_is_refused(database: str, monkeypatch: MP, capsys: Capsys) -> None:
    monkeypatch.setenv("ADMIN_PASSWORD", "short")
    assert cli.main(["create-admin", "boss@example.com"]) == 1
    assert "at least" in capsys.readouterr().err
    assert _find("boss@example.com") is None


def test_prompts_for_the_password(database: str, monkeypatch: MP) -> None:
    answers = iter([PASSWORD, PASSWORD])
    monkeypatch.setattr(cli.getpass, "getpass", lambda _prompt: next(answers))  # pyright: ignore[reportUnknownLambdaType, reportUnknownArgumentType]
    assert cli.main(["create-admin", "boss@example.com"]) == 0
    assert _find("boss@example.com") is not None


def test_prompt_mismatch(database: str, monkeypatch: MP, capsys: Capsys) -> None:
    answers = iter([PASSWORD, "something else entirely"])
    monkeypatch.setattr(cli.getpass, "getpass", lambda _prompt: next(answers))  # pyright: ignore[reportUnknownLambdaType, reportUnknownArgumentType]
    assert cli.main(["create-admin", "boss@example.com"]) == 1
    assert "do not match" in capsys.readouterr().err


def test_without_database_url(monkeypatch: MP, capsys: Capsys) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("ADMIN_PASSWORD", PASSWORD)
    get_settings.cache_clear()
    get_engine.cache_clear()
    assert cli.main(["create-admin", "boss@example.com"]) == 1
    assert "DATABASE_URL is not set" in capsys.readouterr().err


def test_no_terminal_and_no_password(database: str, monkeypatch: MP, capsys: Capsys) -> None:
    def no_input(_prompt: str) -> str:
        raise EOFError

    monkeypatch.setattr(cli.getpass, "getpass", no_input)
    assert cli.main(["create-admin", "boss@example.com"]) == 1
    assert "Set ADMIN_PASSWORD" in capsys.readouterr().err


def test_seed_dev_admin_once(database: str, monkeypatch: MP, capsys: Capsys) -> None:
    monkeypatch.setenv("APP_ENV", "development")
    get_settings.cache_clear()
    assert cli.main(["seed-dev-admin"]) == 0
    assert "Created the development admin admin@localhost" in capsys.readouterr().out
    user = _find("admin@localhost")
    assert user is not None
    assert user.role == Role.ADMIN
    # Stored as an Argon2id hash, never as plain text.
    assert user.password_hash != "admin"
    assert user.password_hash.startswith("$argon2id$")
    assert verify_password(user.password_hash, "admin")
    # Running it again changes nothing.
    assert cli.main(["seed-dev-admin"]) == 0
    assert "Already have" in capsys.readouterr().out


def test_seed_dev_admin_never_runs_in_production(
    database: str, monkeypatch: MP, capsys: Capsys
) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    get_settings.cache_clear()
    assert cli.main(["seed-dev-admin"]) == 0
    assert "Skipped" in capsys.readouterr().out
    assert _find("admin@localhost") is None
