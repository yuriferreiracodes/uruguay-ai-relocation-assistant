import logging
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from functools import lru_cache
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.costs import CostsService, CostsUnavailableError
from app.api.rate_limit import enforce_rate_limit
from app.auth import sessions
from app.auth.passwords import hash_password, verify_password
from app.config import get_settings
from app.db import users
from app.db.models import Role, User
from app.db.session import DatabaseNotConfiguredError, get_sessionmaker
from app.schemas.admin import AdminSession, CostsReport, LoginRequest

logger = logging.getLogger(__name__)

router = APIRouter()

PERIODS = (7, 30, 90)  # days the panel can show
LOGIN_FAILED = "Invalid email or password."


async def admin_db() -> AsyncIterator[AsyncSession]:
    """The admin API needs the users table and a way to sign sessions; without them it is 404."""
    if not sessions.configured():
        raise HTTPException(404, "Not found.")
    try:
        make_session = get_sessionmaker()
    except DatabaseNotConfiguredError as exc:
        raise HTTPException(404, "Not found.") from exc
    async with make_session() as session:
        yield session


def _is_active_admin(user: User) -> bool:
    return user.is_active and user.role == Role.ADMIN


async def current_admin(request: Request, db: Annotated[AsyncSession, Depends(admin_db)]) -> User:
    user_id = sessions.read_token(request.cookies.get(sessions.COOKIE_NAME, ""))
    user = await db.get(User, user_id) if user_id is not None else None
    if user is None or not _is_active_admin(user):
        raise HTTPException(401, "Not signed in.")
    return user


@lru_cache
def _dummy_hash() -> str:
    return hash_password("not a real password, only used for timing")


# Rate limited per IP, so passwords cannot be brute-forced.
@router.post("/admin/login", dependencies=[Depends(enforce_rate_limit)])
async def login(
    body: LoginRequest, response: Response, db: Annotated[AsyncSession, Depends(admin_db)]
) -> AdminSession:
    user = await users.get_by_email(db, body.email)
    # Check a hash even for unknown emails, so the response time does not reveal which exist.
    password_ok = verify_password(user.password_hash if user else _dummy_hash(), body.password)
    if user is None or not password_ok or not _is_active_admin(user):
        raise HTTPException(401, LOGIN_FAILED)

    user.last_login_at = datetime.now(UTC)
    await db.commit()
    response.set_cookie(
        sessions.COOKIE_NAME,
        sessions.create_token(user.id),
        max_age=sessions.TTL_SECONDS,
        path=sessions.COOKIE_PATH,
        httponly=True,  # not readable from JavaScript
        samesite="strict",  # not sent by other sites, so no CSRF
        secure=get_settings().app_env != "development",  # local dev runs on plain http
    )
    return AdminSession(email=user.email)


@router.post("/admin/logout", status_code=204)
async def logout(response: Response) -> None:
    response.delete_cookie(sessions.COOKIE_NAME, path=sessions.COOKIE_PATH)


@router.get("/admin/me", dependencies=[Depends(enforce_rate_limit)])
async def me(admin: Annotated[User, Depends(current_admin)]) -> AdminSession:
    return AdminSession(email=admin.email)


@lru_cache
def get_costs_service() -> CostsService:
    return CostsService(get_settings())


# No rate limit: it needs a login, and changing the period only reads the service's memory.
@router.get("/admin/costs", dependencies=[Depends(current_admin)])
async def costs(
    service: Annotated[CostsService, Depends(get_costs_service)],
    days: int = 30,
    refresh: bool = False,
) -> CostsReport:
    if days not in PERIODS:
        raise HTTPException(422, "Invalid request.")
    try:
        return await service.report(days, refresh=refresh)
    except CostsUnavailableError as exc:
        logger.warning("costs report failed: %s", type(exc).__name__)
        raise HTTPException(502, "Could not read usage from the provider.") from exc
