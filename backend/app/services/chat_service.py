from collections.abc import AsyncGenerator

from app.config import Settings
from app.knowledge.retriever import Retriever
from app.llm.base import LLMClient
from app.schemas.chat import AnswerEnd, AnswerEvent, AnswerStart, AnswerText, ChatRequest
from app.services.scope import OUT_OF_SCOPE_REPLY, classify


class ChatService:
    """scope check -> optional retrieval -> one LLM call."""

    def __init__(self, settings: Settings, llm: LLMClient, retriever: Retriever) -> None:
        self._settings = settings
        self._llm = llm
        self._retriever = retriever

    async def warm_up(self) -> None:
        await self._retriever.warm_up()

    async def aclose(self) -> None:
        await self._llm.aclose()
        await self._retriever.aclose()

    async def stream(self, request: ChatRequest) -> AsyncGenerator[AnswerEvent]:
        category = classify(request.message)
        if category == "out_of_scope":
            yield AnswerStart(category=category)
            yield AnswerText(text=OUT_OF_SCOPE_REPLY[request.language])
            yield AnswerEnd()
            return

        history = request.history[-self._settings.max_history_messages :]
        context = await self._retriever.retrieve(category)
        yield AnswerStart(category=category, sources=context.sources)
        async for text in self._llm.stream(
            message=request.message,
            language=request.language,
            history=history,
            context=context.text,
        ):
            yield AnswerText(text=text)
        yield AnswerEnd()
