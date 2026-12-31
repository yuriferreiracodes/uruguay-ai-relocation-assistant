from collections.abc import AsyncIterator
from typing import Protocol

from app.schemas.chat import ChatMessage, LanguageCode


class LLMError(Exception):
    """Provider failure (HTTP error, bad payload, network)."""


class LLMTimeoutError(LLMError):
    """Provider did not answer in time."""


class LLMClient(Protocol):
    def stream(
        self,
        message: str,
        language: LanguageCode,
        history: list[ChatMessage],
        context: str | None = None,
    ) -> AsyncIterator[str]:
        """The answer, in pieces, as the LLM writes it. Raises LLMError, even after some text."""
        ...

    async def aclose(self) -> None: ...
