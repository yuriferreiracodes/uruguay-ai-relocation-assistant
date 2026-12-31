"""Admin tasks that need the database: python -m app.cli create-admin EMAIL"""

import argparse
import asyncio
import getpass
import os
import sys
from collections.abc import AsyncGenerator, Sequence
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db import users
from app.db.models import Role
from app.db.session import DatabaseNotConfiguredError, get_engine, get_sessionmaker


@asynccontextmanager
async def _database_session() -> AsyncGenerator[AsyncSession]:
    try:
        async with get_sessionmaker()() as session:
            yield session
    finally:
        # Close the pool inside the running loop, or the driver complains at exit.
        await get_engine().dispose()


async def _create_user(email: str, password: str, role: Role) -> None:
    async with _database_session() as session:
        user = await users.create_user(session, email, password, role)
        print(f"Created {user.role} {user.email} (id {user.id}).")


async def _reset_password(email: str, password: str) -> None:
    async with _database_session() as session:
        user = await users.get_by_email(session, email)
        if user is None:
            raise users.UserError("No user with this email.")
        await users.set_password(session, user, password)
        print(f"Password updated for {user.email}.")


async def _seed_dev_admin() -> None:
    async with _database_session() as session:
        created = await users.ensure_dev_admin(session)
        state = "Created" if created else "Already have"
        print(f"{state} the development admin {users.DEV_ADMIN_EMAIL}.")


def _read_password() -> str:
    # ADMIN_PASSWORD is for scripts. Interactive use prompts, so it stays out of shell history.
    if password := os.environ.get("ADMIN_PASSWORD"):
        return password
    password = getpass.getpass("Password: ")
    if password != getpass.getpass("Repeat password: "):
        raise users.UserError("The passwords do not match.")
    return password


def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, help_text in (
        ("create-admin", "create a user with the admin role"),
        ("create-user", "create a user with the regular role"),
        ("reset-password", "set a new password for an existing user"),
    ):
        commands.add_parser(name, help=help_text).add_argument("email")
    commands.add_parser(
        "seed-dev-admin", help="development only: create admin@localhost with password admin"
    )
    return parser.parse_args(argv)


def _run_command(args: argparse.Namespace) -> None:
    if args.command == "create-admin":
        asyncio.run(_create_user(args.email, _read_password(), Role.ADMIN))
    elif args.command == "create-user":
        asyncio.run(_create_user(args.email, _read_password(), Role.USER))
    elif args.command == "reset-password":
        asyncio.run(_reset_password(args.email, _read_password()))
    elif args.command == "seed-dev-admin":
        # Never in production: a known password there would open the admin panel.
        if get_settings().app_env == "development":
            asyncio.run(_seed_dev_admin())
        else:
            print("Skipped: seed-dev-admin only runs with APP_ENV=development.")


def main(argv: Sequence[str] | None = None) -> int:
    args = _parse_args(argv)
    try:
        _run_command(args)
    except DatabaseNotConfiguredError:
        print("DATABASE_URL is not set.", file=sys.stderr)
        return 1
    except EOFError:
        print("No terminal to ask for a password. Set ADMIN_PASSWORD.", file=sys.stderr)
        return 1
    except users.UserError as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
