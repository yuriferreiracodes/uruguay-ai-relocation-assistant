import pytest

from app.config import get_settings


def test_secrets_stay_out_of_the_settings_repr(monkeypatch: pytest.MonkeyPatch) -> None:
    secrets = {
        "LLM_API_KEY": "llm-secret",
        "SESSION_SECRET": "session-secret",
        "OPENAI_ADMIN_KEY": "sk-admin-secret",
        "DATABASE_URL": "mysql://app:db-secret@db/x",
    }
    for name, value in secrets.items():
        monkeypatch.setenv(name, value)
    get_settings.cache_clear()
    text = repr(get_settings())
    for value in secrets.values():
        assert value not in text
    assert "mysql" not in text
    get_settings.cache_clear()
