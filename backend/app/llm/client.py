import httpx

from app.config import Settings
from app.llm.base import LLMError, LLMResponse, LLMTimeoutError
from app.llm.prompts import build_system_prompt
from app.schemas.chat import ChatMessage, LanguageCode


class OpenAICompatibleClient:
    """Talks to any OpenAI-compatible /chat/completions endpoint."""

    def __init__(self, settings: Settings, http: httpx.AsyncClient | None = None) -> None:
        self._settings = settings
        self._http = http

    async def answer(
        self,
        message: str,
        language: LanguageCode,
        history: list[ChatMessage],
        context: str | None = None,
    ) -> LLMResponse:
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
        }
        url = f"{settings.llm_base_url.rstrip('/')}/chat/completions"
        headers = {"Authorization": f"Bearer {settings.llm_api_key}"}

        try:
            if self._http is not None:
                response = await self._http.post(url, json=payload, headers=headers)
            else:
                async with httpx.AsyncClient(timeout=settings.llm_timeout_seconds) as http:
                    response = await http.post(url, json=payload, headers=headers)
            response.raise_for_status()
            text = response.json()["choices"][0]["message"]["content"]
        except httpx.TimeoutException as exc:
            raise LLMTimeoutError("LLM request timed out") from exc
        except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
            raise LLMError("LLM request failed") from exc

        if not isinstance(text, str) or not text.strip():
            raise LLMError("LLM returned an empty answer")
        return LLMResponse(text=text.strip())
