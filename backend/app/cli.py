"""Admin tasks that need the database: python -m app.cli create-admin EMAIL"""

import argparse
import asyncio
import getpass
import os
import sys
from collections.abc import Sequence

from app.config import get_settings
from app.db import users
from app.db.models import Role
from app.db.session import DatabaseNotConfiguredError, get_engine, get_sessionmaker


async def run(command: str, email: str, password: str) -> None:
    try:
        async with get_sessionmaker()() as session:
            if command == "reset-password":
                user = await users.get_by_email(session, email)
                if user is None:
                    raise users.UserError("No user with this email.")
                await users.set_password(session, user, password)
                print(f"Password updated for {user.email}.")
            else:
                role = Role.ADMIN if command == "create-admin" else Role.USER
                user = await users.create_user(session, email, password, role)
                print(f"Created {user.role} {user.email} (id {user.id}).")
    finally:
        # Close the pool inside the running loop, or the driver complains at exit.
        await get_engine().dispose()


async def seed_dev_admin() -> None:
    try:
        async with get_sessionmaker()() as session:
            created = await users.ensure_dev_admin(session)
        state = "Created" if created else "Already have"
        print(f"{state} the development admin {users.DEV_ADMIN_EMAIL}.")
    finally:
        await get_engine().dispose()


def _password() -> str:
    # ADMIN_PASSWORD is for scripts. Interactive use prompts, so it stays out of shell history.
    if given := os.environ.get("ADMIN_PASSWORD"):
        return given
    password = getpass.getpass("Password: ")
    if password != getpass.getpass("Repeat password: "):
        raise users.UserError("The passwords do not match.")
    return password


def main(argv: Sequence[str] | None = None) -> int:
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
    args = parser.parse_args(argv)

    try:
        if args.command == "seed-dev-admin":
            # Never in production: a known password there would open the admin panel.
            if get_settings().app_env != "development":
                print("Skipped: seed-dev-admin only runs with APP_ENV=development.")
                return 0
            asyncio.run(seed_dev_admin())
            return 0
        password = _password()
        asyncio.run(run(args.command, args.email, password))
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
