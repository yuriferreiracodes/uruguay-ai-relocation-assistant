import json
from collections.abc import AsyncIterator

import httpx

from app.config import Settings
from app.http import new_http_client
from app.llm.base import LLMError, LLMTimeoutError
from app.llm.prompts import build_system_prompt
from app.schemas.chat import ChatMessage, LanguageCode


class OpenAICompatibleClient:
    """Talks to any OpenAI-compatible /chat/completions endpoint."""

    def __init__(self, settings: Settings, http: httpx.AsyncClient | None = None) -> None:
        self._settings = settings
        self._http = http or new_http_client(timeout=settings.llm_timeout_seconds)

    async def aclose(self) -> None:
        await self._http.aclose()

    async def stream(
        self,
        message: str,
        language: LanguageCode,
        history: list[ChatMessage],
        context: str | None = None,
    ) -> AsyncIterator[str]:
        settings = self._settings
        if not settings.llm_api_key:
            raise LLMError("LLM_API_KEY is not configured")

        messages: list[dict[str, str]] = [
            {"role": "system", "content": build_system_prompt(language, context)},
            *({"role": turn.role, "content": turn.content} for turn in history),
            {"role": "user", "content": message},
        ]
        payload = {
            "model": settings.llm_model,
            "messages": messages,
            "max_tokens": settings.max_output_tokens,
            "temperature": 0,  # legal requirements: the same question gets the same answer
            "stream": True,
        }
        url = f"{settings.llm_base_url.rstrip('/')}/chat/completions"
        headers = {"Authorization": f"Bearer {settings.llm_api_key}"}

        has_text = False
        try:
            async with self._http.stream("POST", url, json=payload, headers=headers) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if text := _text_of(line):
                        has_text = has_text or not text.isspace()
                        yield text
        except httpx.TimeoutException as exc:
            raise LLMTimeoutError("LLM request timed out") from exc
        except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
            raise LLMError("LLM request failed") from exc
        if not has_text:
            raise LLMError("LLM returned an empty answer")


def _text_of(line: str) -> str | None:
    """The piece of the answer in one line of the stream: `data: {"choices": [...]}`."""
    data = line.removeprefix("data:").strip()
    if not line.startswith("data:") or data == "[DONE]":
        return None
    choices = json.loads(data)["choices"]
    return choices[0]["delta"].get("content") if choices else None
