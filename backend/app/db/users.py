from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.passwords import MIN_PASSWORD_LENGTH, hash_password
from app.db.models import Role, User


class UserError(ValueError):
    """The user cannot be created or changed. The message is safe to show."""


def normalize_email(email: str) -> str:
    return email.strip().lower()


async def get_by_email(session: AsyncSession, email: str) -> User | None:
    result = await session.execute(select(User).where(User.email == normalize_email(email)))
    return result.scalar_one_or_none()


async def create_user(
    session: AsyncSession, email: str, password: str, role: Role = Role.USER
) -> User:
    email = normalize_email(email)
    if "@" not in email or len(email) > 255:
        raise UserError("Invalid email address.")
    if len(password) < MIN_PASSWORD_LENGTH:
        raise UserError(f"The password needs at least {MIN_PASSWORD_LENGTH} characters.")
    user = User(email=email, password_hash=hash_password(password), role=role.value)
    session.add(user)
    try:
        await session.commit()
    except IntegrityError as exc:  # the unique index on email is the source of truth
        await session.rollback()
        raise UserError("A user with this email already exists.") from exc
    return user


async def set_password(session: AsyncSession, user: User, password: str) -> None:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise UserError(f"The password needs at least {MIN_PASSWORD_LENGTH} characters.")
    user.password_hash = hash_password(password)
    await session.commit()
