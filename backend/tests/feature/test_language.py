import httpx
import pytest

from tests.conftest import FakeLLM, chat_body


@pytest.mark.parametrize("language", ["pt-BR", "es", "en", "fr", "de", "it"])
async def test_language_passed_to_llm(
    client: httpx.AsyncClient, llm: FakeLLM, language: str
) -> None:
    r = await client.post("/api/chat", json=chat_body(language=language))
    assert r.status_code == 200
    assert llm.calls[0]["language"] == language


async def test_invalid_language_rejected(client: httpx.AsyncClient, llm: FakeLLM) -> None:
    r = await client.post("/api/chat", json=chat_body(language="xx"))
    assert r.status_code == 422
    assert llm.calls == []
