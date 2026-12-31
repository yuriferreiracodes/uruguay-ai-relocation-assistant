import asyncio
import json
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime, time
from typing import Any

import httpx
import pytest

from app.api.chat import get_chat_service
from app.api.rate_limit import limiter
from app.config import get_settings
from app.knowledge.retriever import RetrievedContext
from app.main import create_app
from app.schemas.chat import ChatMessage, LanguageCode
from app.services.chat_service import ChatService


def chat_body(
    message: str = "Can I get residency in Uruguay?", **extra: object
) -> dict[str, object]:
    return {"language": "en", "message": message, **extra}


def answer_events(response: httpx.Response) -> list[dict[str, Any]]:
    return [json.loads(line) for line in response.text.splitlines()]


class FakeLLM:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []
        self.pieces = ["fake ", "answer"]
        self.error: Exception | None = None  # raised before the text
        self.error_after_text: Exception | None = None
        self.can_finish = asyncio.Event()  # clear it to stop the LLM after its first piece
        self.can_finish.set()
        self.closed = False

    async def stream(
        self,
        message: str,
        language: LanguageCode,
        history: list[ChatMessage],
        context: str | None = None,
    ) -> AsyncIterator[str]:
        self.calls.append(
            {"message": message, "language": language, "history": history, "context": context}
        )
        if self.error:
            raise self.error
        try:
            for piece in self.pieces:
                yield piece
                await self.can_finish.wait()
            if self.error_after_text:
                raise self.error_after_text
        finally:
            self.closed = True

    async def aclose(self) -> None: ...


class FakeRetriever:
    def __init__(self) -> None:
        self.result = RetrievedContext()
        self.categories: list[str] = []

    async def retrieve(self, category: str) -> RetrievedContext:
        self.categories.append(category)
        return self.result


@pytest.fixture(autouse=True)
def _reset(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_API_KEY", "secret-test-key")
    get_settings.cache_clear()
    limiter._hits.clear()  # pyright: ignore[reportPrivateUsage]


@pytest.fixture
def llm() -> FakeLLM:
    return FakeLLM()


@pytest.fixture
def retriever() -> FakeRetriever:
    return FakeRetriever()


@pytest.fixture
async def client(llm: FakeLLM, retriever: FakeRetriever) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app()
    service = ChatService(get_settings(), llm, retriever)  # type: ignore[arg-type]
    app.dependency_overrides[get_chat_service] = lambda: service
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


# Costs panel: a fake OpenAI organization Usage and Costs API.
TODAY = date(2026, 11, 7)


def ts(day: date) -> int:
    return int(datetime.combine(day, time.min, tzinfo=UTC).timestamp())


def openai_mock(calls: list[httpx.Request], status: int = 200) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if status != 200:
            return httpx.Response(status, json={"error": "nope"})
        if request.url.path.endswith("/usage/completions"):
            data: list[dict[str, Any]] = [
                {
                    "start_time": ts(date(2026, 11, 6)),
                    "results": [
                        {
                            "input_tokens": 3000,
                            "output_tokens": 400,
                            "input_cached_tokens": 100,
                            "num_model_requests": 2,
                        },
                    ],
                },
                {
                    "start_time": ts(date(2026, 10, 20)),
                    "results": [
                        {"input_tokens": 1000, "output_tokens": 600, "num_model_requests": 1},
                    ],
                },
            ]
        else:
            data = [
                {"start_time": ts(date(2026, 11, 6)), "results": [{"amount": {"value": 0.5}}]},
                {"start_time": ts(date(2026, 10, 20)), "results": [{"amount": {"value": 0.25}}]},
            ]
        start, end = (int(request.url.params[name]) for name in ("start_time", "end_time"))
        data = [bucket for bucket in data if start <= bucket["start_time"] < end]
        return httpx.Response(200, json={"data": data, "has_more": False, "next_page": None})

    return httpx.MockTransport(handler)


@pytest.fixture
def admin_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("SESSION_SECRET", "test-session-secret")
    monkeypatch.setenv("OPENAI_ADMIN_KEY", "sk-admin-test")
    monkeypatch.setenv("MONTHLY_BUDGET_USD", "10")
    get_settings.cache_clear()
