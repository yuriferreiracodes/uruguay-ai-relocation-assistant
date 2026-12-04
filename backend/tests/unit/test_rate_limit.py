import pytest
from starlette.requests import Request

from app.api import rate_limit
from app.api.rate_limit import RateLimiter, client_ip
from app.config import get_settings


def test_blocks_after_limit_and_resets_after_window(monkeypatch: pytest.MonkeyPatch) -> None:
    now = 100.0
    monkeypatch.setattr(rate_limit.time, "monotonic", lambda: now)
    limiter = RateLimiter()

    def hit(key: str = "ip") -> bool:
        return limiter.check(key, limit=2, window=60)

    assert [hit(), hit(), hit()] == [True, True, False]
    assert hit("other-ip")

    now += 60
    assert hit()


def test_proxy_header_used_only_when_trusted(monkeypatch: pytest.MonkeyPatch) -> None:
    headers = [(b"x-forwarded-for", b"1.1.1.1, 2.2.2.2")]
    request = Request({"type": "http", "headers": headers, "client": ("10.0.0.1", 1234)})
    assert client_ip(request) == "10.0.0.1"

    monkeypatch.setenv("TRUST_PROXY_HEADERS", "true")
    get_settings.cache_clear()
    assert client_ip(request) == "2.2.2.2"
