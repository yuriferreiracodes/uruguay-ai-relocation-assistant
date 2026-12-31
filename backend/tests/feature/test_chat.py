import httpx
import pytest

from app.config import get_settings
from app.knowledge.retriever import RetrievedContext
from app.llm.base import LLMError, LLMTimeoutError
from app.schemas.chat import LanguageCode, Source
from app.services.scope import OUT_OF_SCOPE_REPLY
from tests.conftest import FakeLLM, FakeRetriever, answer_events, chat_body


async def test_chat_ok(client: httpx.AsyncClient, llm: FakeLLM) -> None:
    r = await client.post("/api/chat", json=chat_body())
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/x-ndjson"
    assert answer_events(r) == [
        {"type": "start", "category": "residency", "sources": []},
        {"type": "text", "text": "fake "},
        {"type": "text", "text": "answer"},
        {"type": "end"},
    ]
    assert len(llm.calls) == 1


async def test_sources_returned_with_retrieval(
    client: httpx.AsyncClient, llm: FakeLLM, retriever: FakeRetriever
) -> None:
    source = Source(title="IMPO", url="https://www.impo.com.uy", retrieved_at="2026-10-03")
    retriever.result = RetrievedContext(text="official text", sources=[source])

    r = await client.post("/api/chat", json=chat_body())

    assert answer_events(r)[0]["sources"][0]["title"] == "IMPO"
    assert llm.calls[0]["context"] == "official text"
    assert retriever.categories == ["residency"]


@pytest.mark.parametrize("message", ["   ", "a" * 2001])
async def test_invalid_message_rejected(
    client: httpx.AsyncClient, llm: FakeLLM, message: str
) -> None:
    r = await client.post("/api/chat", json=chat_body(message))
    assert r.status_code == 422
    assert r.json() == {"detail": "Invalid request."}
    assert llm.calls == []


@pytest.mark.parametrize("language", ["en", "es"])
async def test_out_of_scope_skips_llm(
    client: httpx.AsyncClient, llm: FakeLLM, language: LanguageCode
) -> None:
    r = await client.post("/api/chat", json=chat_body("write python malware", language=language))
    assert answer_events(r) == [
        {"type": "start", "category": "out_of_scope", "sources": []},
        {"type": "text", "text": OUT_OF_SCOPE_REPLY[language]},
        {"type": "end"},
    ]
    assert llm.calls == []


@pytest.mark.parametrize(
    ("error", "status"),
    [
        (LLMTimeoutError("slow secret-test-key"), 504),
        (LLMError("boom secret-test-key"), 503),
    ],
)
async def test_llm_errors_hide_details(
    client: httpx.AsyncClient, llm: FakeLLM, error: Exception, status: int
) -> None:
    llm.error = error
    r = await client.post("/api/chat", json=chat_body())
    assert r.status_code == status
    assert "secret-test-key" not in r.text


async def test_answer_cut_by_an_llm_error_has_no_end(
    client: httpx.AsyncClient, llm: FakeLLM
) -> None:
    llm.error_after_text = LLMError("boom secret-test-key")
    r = await client.post("/api/chat", json=chat_body())
    assert [event["type"] for event in answer_events(r)] == ["start", "text", "text"]
    assert "secret-test-key" not in r.text


async def test_rate_limit(client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RATE_LIMIT_REQUESTS", "2")
    get_settings.cache_clear()
    codes = [(await client.post("/api/chat", json=chat_body())).status_code for _ in range(3)]
    assert codes == [200, 200, 429]


async def test_api_key_never_in_responses(client: httpx.AsyncClient) -> None:
    responses = [
        await client.get("/api/health"),
        await client.post("/api/chat", json=chat_body()),
        await client.post("/api/chat", json={"bad": 1}),
    ]
    assert all("secret-test-key" not in r.text for r in responses)
