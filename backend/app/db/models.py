from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import Boolean, String, true
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, UTCDateTime


class Role(StrEnum):
    """What a user may do. Stored as a plain string, so adding a role needs no schema change."""

    ADMIN = "admin"
    USER = "user"


def _now() -> datetime:
    return datetime.now(UTC)


class User(Base):
    """One table for every kind of account. Admins are users with role "admin"."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Stored lowercase (see app.db.users.normalize_email), so lookups are exact.
    email: Mapped[str] = mapped_column(String(255), unique=True)
    # Argon2id hash, never the password.
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default=Role.USER.value)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=_now)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=_now, onupdate=_now)
    last_login_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), default=None)

    @property
    def is_admin(self) -> bool:
        return self.is_active and self.role == Role.ADMIN
