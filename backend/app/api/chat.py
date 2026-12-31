import logging
from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import aclosing
from functools import lru_cache
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from app.api.rate_limit import enforce_rate_limit
from app.config import get_settings
from app.knowledge.retriever import Retriever
from app.llm.base import LLMError, LLMTimeoutError
from app.llm.client import OpenAICompatibleClient
from app.schemas.chat import AnswerEvent, ChatRequest
from app.services.chat_service import ChatService

logger = logging.getLogger(__name__)
router = APIRouter()


@lru_cache
def get_chat_service() -> ChatService:
    settings = get_settings()
    return ChatService(settings, OpenAICompatibleClient(settings), Retriever(settings))


@router.post("/chat", dependencies=[Depends(enforce_rate_limit)])
async def chat(
    request: ChatRequest, service: Annotated[ChatService, Depends(get_chat_service)]
) -> StreamingResponse:
    """The answer as the LLM writes it. See AnswerEvent for the format of each line."""
    events = service.stream(request)
    try:
        # The start and the first text: a failure before the text is a normal HTTP error.
        opening = [await anext(events), await anext(events)]
    except LLMTimeoutError as exc:
        logger.warning("LLM timeout")
        raise HTTPException(504, "The AI service took too long to respond.") from exc
    except LLMError as exc:
        logger.error("LLM error: %s", exc)
        raise HTTPException(503, "The AI service is temporarily unavailable.") from exc
    return StreamingResponse(
        _json_lines(opening, events),
        media_type="application/x-ndjson",
        # Proxies must pass each piece on, not wait for the whole answer.
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


async def _json_lines(
    opening: list[AnswerEvent], events: AsyncGenerator[AnswerEvent]
) -> AsyncIterator[str]:
    async with aclosing(events):  # if the user leaves, the LLM request is closed too
        for event in opening:
            yield event.model_dump_json() + "\n"
        try:
            async for event in events:
                yield event.model_dump_json() + "\n"
        except LLMError as exc:
            logger.error("LLM error, the answer was cut: %s", exc)
