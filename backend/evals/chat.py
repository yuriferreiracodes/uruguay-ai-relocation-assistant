"""Runs a question through the same ChatService the API uses, with the real LLM and pages."""

from dataclasses import dataclass

from app.config import Settings
from app.knowledge.retriever import RetrievedContext, Retriever
from app.llm.client import OpenAICompatibleClient
from app.schemas.chat import AnswerStart, AnswerText, Category, ChatRequest, LanguageCode, Source
from app.services.chat_service import ChatService


class RecordingRetriever(Retriever):
    """The real retriever, keeping the last context so the judge can see what the LLM saw."""

    last: RetrievedContext | None = None

    async def retrieve(self, category: str) -> RetrievedContext:
        self.last = await super().retrieve(category)
        return self.last


@dataclass(frozen=True)
class Answer:
    text: str
    category: Category
    sources: list[Source]
    context: RetrievedContext | None


class Chat:
    """Runs a question through the same ChatService the API uses."""

    def __init__(self, settings: Settings) -> None:
        self._retriever = RecordingRetriever(settings)
        self._service = ChatService(settings, OpenAICompatibleClient(settings), self._retriever)

    async def ask(self, language: LanguageCode, message: str) -> Answer:
        self._retriever.last = None
        request = ChatRequest.model_validate({"language": language, "message": message})
        events = [event async for event in self._service.stream(request)]
        start = next(event for event in events if isinstance(event, AnswerStart))
        return Answer(
            text="".join(event.text for event in events if isinstance(event, AnswerText)),
            category=start.category,
            sources=start.sources,
            context=self._retriever.last,
        )
