import pytest
from starlette.requests import Request

from app.api import rate_limit
from app.api.rate_limit import RateLimiter, client_ip
from app.config import get_settings


def make_request(forwarded_for: str | None = None) -> Request:
    headers = [(b"x-forwarded-for", forwarded_for.encode())] if forwarded_for else []
    return Request({"type": "http", "headers": headers, "client": ("10.0.0.1", 1234)})


def test_blocks_after_limit_and_resets_after_window(monkeypatch: pytest.MonkeyPatch) -> None:
    now = 100.0
    monkeypatch.setattr(rate_limit.time, "monotonic", lambda: now)
    limiter = RateLimiter()

    assert limiter.check("ip", limit=2, window=60)
    assert limiter.check("ip", limit=2, window=60)
    assert not limiter.check("ip", limit=2, window=60)
    assert limiter.check("other-ip", limit=2, window=60)

    now += 60
    assert limiter.check("ip", limit=2, window=60)


def test_proxy_header_ignored_unless_trusted(monkeypatch: pytest.MonkeyPatch) -> None:
    request = make_request(forwarded_for="1.1.1.1, 2.2.2.2")
    assert client_ip(request) == "10.0.0.1"

    monkeypatch.setenv("TRUST_PROXY_HEADERS", "true")
    get_settings.cache_clear()
    assert client_ip(request) == "2.2.2.2"
