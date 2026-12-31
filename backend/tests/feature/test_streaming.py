"""The answer must reach the user while the LLM is still writing it.

httpx's ASGITransport collects the whole body first, so these tests talk to the app directly.
"""

import asyncio
import json
from typing import Any

import pytest
from fastapi import FastAPI

from app.api import chat
from app.config import get_settings
from app.main import create_app
from app.services.chat_service import ChatService
from tests.conftest import FakeLLM, FakeRetriever, chat_body


class Browser:
    """Sends one question to the app, and sees each piece of the answer when it is sent."""

    def __init__(self, app: FastAPI) -> None:
        self.received = ""
        self.left = asyncio.Event()
        self._changed = asyncio.Event()
        self._question_sent = False
        path = "/api/chat"
        scope = {
            "type": "http",
            "method": "POST",
            "path": path,
            "raw_path": path.encode(),
            "query_string": b"",
            "headers": [(b"content-type", b"application/json")],
            "client": ("127.0.0.1", 1),
        }
        self.request = asyncio.ensure_future(app(scope, self._receive, self._send))

    async def _receive(self) -> dict[str, Any]:
        if not self._question_sent:
            self._question_sent = True
            return {"type": "http.request", "body": json.dumps(chat_body()).encode()}
        await self.left.wait()
        return {"type": "http.disconnect"}

    async def _send(self, message: Any) -> None:
        self.received += message.get("body", b"").decode()
        self._changed.set()

    async def wait_for(self, text: str) -> None:
        async with asyncio.timeout(2):
            while text not in self.received:
                self._changed.clear()
                await self._changed.wait()


def make_app(llm: FakeLLM) -> FastAPI:
    app = create_app()
    service = ChatService(get_settings(), llm, FakeRetriever())  # type: ignore[arg-type]
    app.dependency_overrides[chat.get_chat_service] = lambda: service
    return app


async def test_text_arrives_while_the_llm_is_still_writing(llm: FakeLLM) -> None:
    llm.can_finish.clear()
    browser = Browser(make_app(llm))

    await browser.wait_for("fake ")  # fails if anything holds the text until the end
    assert "answer" not in browser.received
    assert not browser.request.done()

    llm.can_finish.set()
    await browser.wait_for('"end"')
    assert "answer" in browser.received


async def test_llm_request_is_closed_when_the_user_leaves(llm: FakeLLM) -> None:
    llm.can_finish.clear()
    browser = Browser(make_app(llm))
    await browser.wait_for("fake ")
    assert not llm.closed

    browser.left.set()
    async with asyncio.timeout(2):
        await browser.request
    assert llm.closed


async def test_app_starts_without_waiting_for_the_official_pages(
    llm: FakeLLM, monkeypatch: pytest.MonkeyPatch
) -> None:
    class SlowRetriever(FakeRetriever):
        async def warm_up(self) -> None:
            await asyncio.Event().wait()

        async def aclose(self) -> None: ...

    service = ChatService(get_settings(), llm, SlowRetriever())  # type: ignore[arg-type]
    monkeypatch.setattr(chat, "get_chat_service", lambda: service)
    app = create_app()
    async with asyncio.timeout(2), app.router.lifespan_context(app):
        pass
