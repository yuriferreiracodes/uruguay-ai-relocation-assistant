"""Admin login sessions: a signed cookie holding the user id and an expiry time.

No session table: the HMAC signature proves the server issued the cookie, and every request
still loads the user, so a disabled or demoted admin loses access straight away.
"""

import base64
import hashlib
import hmac
import time

from app.config import get_settings

COOKIE_NAME = "admin_session"
COOKIE_PATH = "/api/admin"
TTL_SECONDS = 8 * 60 * 60
# Development only, so a login survives the dev server's reloads. Never used in production.
_DEV_SECRET = "development-only-session-secret"


def configured() -> bool:
    settings = get_settings()
    return bool(settings.session_secret) or settings.app_env == "development"


def _secret() -> bytes:
    settings = get_settings()
    if settings.session_secret:
        return settings.session_secret.encode()
    if settings.app_env == "development":
        return _DEV_SECRET.encode()
    raise RuntimeError("SESSION_SECRET is not set.")


def _sign(payload: str) -> str:
    digest = hmac.new(_secret(), payload.encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest).decode().rstrip("=")


def create_token(user_id: int, now: float | None = None) -> str:
    if now is None:
        now = time.time()
    expires = int(now + TTL_SECONDS)
    payload = f"{user_id}.{expires}"
    return f"{payload}.{_sign(payload)}"


def read_token(token: str, now: float | None = None) -> int | None:
    """The user id, or None if the token is malformed, tampered with or expired."""
    if now is None:
        now = time.time()
    parts = token.split(".")
    if len(parts) != 3:
        return None
    user_id, expires, signature = parts
    if not user_id.isdigit() or not expires.isdigit():
        return None
    if not hmac.compare_digest(signature, _sign(f"{user_id}.{expires}")):
        return None
    if int(expires) < now:
        return None
    return int(user_id)
