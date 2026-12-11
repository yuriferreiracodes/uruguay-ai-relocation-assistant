import pytest

from app.auth import sessions
from app.config import get_settings

NOW = 1_800_000_000.0


@pytest.fixture(autouse=True)
def _secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("SESSION_SECRET", "test-session-secret")
    get_settings.cache_clear()


def test_round_trip() -> None:
    assert sessions.read_token(sessions.create_token(42, now=NOW), now=NOW) == 42


def test_expires() -> None:
    token = sessions.create_token(42, now=NOW)
    assert sessions.read_token(token, now=NOW + sessions.TTL_SECONDS - 1) == 42
    assert sessions.read_token(token, now=NOW + sessions.TTL_SECONDS + 1) is None


@pytest.mark.parametrize(
    "token",
    ["", "garbage", "42", "42.1900000000", "x.1900000000.sig", "42.1900000000.forged"],
)
def test_malformed_or_forged_is_rejected(token: str) -> None:
    assert sessions.read_token(token, now=NOW) is None


def test_changing_the_user_id_breaks_the_signature() -> None:
    _, expires, signature = sessions.create_token(42, now=NOW).split(".")
    assert sessions.read_token(f"1.{expires}.{signature}", now=NOW) is None


def test_another_secret_does_not_accept_the_token(monkeypatch: pytest.MonkeyPatch) -> None:
    token = sessions.create_token(42, now=NOW)
    monkeypatch.setenv("SESSION_SECRET", "another-secret")
    get_settings.cache_clear()
    assert sessions.read_token(token, now=NOW) is None


def test_production_needs_a_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SESSION_SECRET")
    get_settings.cache_clear()
    assert not sessions.configured()
    with pytest.raises(RuntimeError):
        sessions.create_token(42)


def test_development_works_without_a_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SESSION_SECRET")
    monkeypatch.setenv("APP_ENV", "development")
    get_settings.cache_clear()
    assert sessions.configured()
    assert sessions.read_token(sessions.create_token(7, now=NOW), now=NOW) == 7
