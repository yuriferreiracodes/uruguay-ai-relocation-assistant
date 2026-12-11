"""Runs a question through the same ChatService the API uses, with the real LLM and pages."""

from dataclasses import dataclass

from app.config import Settings
from app.knowledge.retriever import RetrievedContext, Retriever
from app.llm.client import OpenAICompatibleClient
from app.schemas.chat import ChatRequest, ChatResponse, LanguageCode
from app.services.chat_service import ChatService


class RecordingRetriever(Retriever):
    """The real retriever, keeping the last context so the judge can see what the LLM saw."""

    last: RetrievedContext | None = None

    async def retrieve(self, category: str) -> RetrievedContext:
        self.last = await super().retrieve(category)
        return self.last


@dataclass(frozen=True)
class Answer:
    response: ChatResponse
    context: RetrievedContext | None


class Chat:
    """Runs a question through the same ChatService the API uses."""

    def __init__(self, settings: Settings) -> None:
        self._retriever = RecordingRetriever(settings)
        self._service = ChatService(settings, OpenAICompatibleClient(settings), self._retriever)

    async def ask(self, language: LanguageCode, message: str) -> Answer:
        self._retriever.last = None
        request = ChatRequest.model_validate({"language": language, "message": message})
        response = await self._service.handle(request)
        return Answer(response=response, context=self._retriever.last)
