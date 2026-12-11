import httpx
import pytest

from app.schemas.chat import LANGUAGES, LanguageCode
from tests.conftest import FakeLLM, chat_body


@pytest.mark.parametrize("language", LANGUAGES)
async def test_language_passed_to_llm(
    client: httpx.AsyncClient, llm: FakeLLM, language: LanguageCode
) -> None:
    r = await client.post("/api/chat", json=chat_body(language=language))
    assert r.status_code == 200
    assert llm.calls[0]["language"] == language


async def test_invalid_language_rejected(client: httpx.AsyncClient, llm: FakeLLM) -> None:
    r = await client.post("/api/chat", json=chat_body(language="xx"))
    assert r.status_code == 422
    assert llm.calls == []
