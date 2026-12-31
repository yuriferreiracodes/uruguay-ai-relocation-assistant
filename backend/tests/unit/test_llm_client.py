import asyncio
import json
from collections.abc import AsyncIterator
from typing import Any, cast

import httpx
import pytest

from app.config import get_settings
from app.llm.base import LLMError, LLMTimeoutError
from app.llm.client import OpenAICompatibleClient
from app.schemas.chat import ChatMessage


def make(handler: httpx.MockTransport) -> OpenAICompatibleClient:
    return OpenAICompatibleClient(get_settings(), httpx.AsyncClient(transport=handler))


def sse(*pieces: str) -> str:
    """A chat completion stream, as OpenAI sends it. Its last chunk can have no choices."""
    lines = [json.dumps({"choices": [{"delta": {"content": piece}}]}) for piece in pieces]
    return "".join(f"data: {line}\n\n" for line in [*lines, '{"choices": []}', "[DONE]"])


async def read_all(client: OpenAICompatibleClient) -> str:
    return "".join([piece async for piece in client.stream("hi", "en", [])])


async def test_request_shape_and_language() -> None:
    seen: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["auth"] = request.headers["authorization"]
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, text=sse("", "ho", "la"))

    client = make(httpx.MockTransport(handler))
    pieces = client.stream(
        "hi", "pt-BR", [ChatMessage(role="user", content="before")], context="CTX"
    )
    assert [piece async for piece in pieces] == ["ho", "la"]
    body = cast(dict[str, Any], seen["body"])
    assert body["max_tokens"] == 600
    assert body["temperature"] == 0
    assert body["stream"] is True
    msgs = cast(list[dict[str, str]], body["messages"])
    assert "Portuguese (Brazil)" in msgs[0]["content"]
    assert "CTX" in msgs[0]["content"]
    assert [m["role"] for m in msgs] == ["system", "user", "user"]
    assert seen["auth"] == "Bearer secret-test-key"


async def test_timeout() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("t", request=request)

    with pytest.raises(LLMTimeoutError):
        await read_all(make(httpx.MockTransport(handler)))


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(429),
        httpx.Response(500),
        httpx.Response(200, text='data: {"nope": 1}\n\n'),
        httpx.Response(200, text="data: not json\n\n"),
        httpx.Response(200, text="data: [DONE]\n\n"),
    ],
    ids=["rate-limited", "server-error", "malformed", "not-json", "empty"],
)
async def test_bad_provider_response(response: httpx.Response) -> None:
    client = make(httpx.MockTransport(lambda r: response))
    with pytest.raises(LLMError):
        await read_all(client)


async def test_missing_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_API_KEY", "")
    get_settings.cache_clear()
    with pytest.raises(LLMError):
        await read_all(OpenAICompatibleClient(get_settings()))


async def test_each_piece_is_given_as_soon_as_it_arrives() -> None:
    provider_can_finish = asyncio.Event()

    async def body() -> AsyncIterator[bytes]:
        yield b'data: {"choices": [{"delta": {"content": "first"}}]}\n\n'
        await provider_can_finish.wait()
        yield b'data: {"choices": [{"delta": {"content": " last"}}]}\n\n'

    client = make(httpx.MockTransport(lambda r: httpx.Response(200, content=body())))
    pieces = client.stream("hi", "en", [])
    async with asyncio.timeout(2):
        assert await anext(pieces) == "first"
    provider_can_finish.set()
    assert await anext(pieces) == " last"
