from typing import Literal, cast, get_args

from pydantic import BaseModel, Field, field_validator

from app.config import get_settings

# The backend's one list of supported languages. The frontend has one too, LANGUAGES in
# frontend/src/i18n/index.ts, and tests/unit/test_languages.py keeps every per-language
# map and file equal to it. To add a language, add it here and there, then run the tests:
# they name each place that still needs it.
LanguageCode = Literal["pt-BR", "es", "en", "fr", "de", "it"]
LANGUAGES = cast(tuple[LanguageCode, ...], get_args(LanguageCode))

Category = Literal[
    "nationality",
    "citizenship",
    "residency",
    "immigration",
    "documents",
    "cities",
    "cost_of_living",
    "banking",
    "education",
    "employment",
    "healthcare",
    "taxes",
    "culture",
    "transport",
    "housing",
    "general_uruguay",
    "out_of_scope",
]

MAX_HISTORY_INPUT = 50
MAX_HISTORY_CONTENT = 8000


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=MAX_HISTORY_CONTENT)


class ChatRequest(BaseModel):
    language: LanguageCode
    message: str
    history: list[ChatMessage] = Field(
        default_factory=list[ChatMessage], max_length=MAX_HISTORY_INPUT
    )

    @field_validator("message")
    @classmethod
    def _validate_message(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("message must not be empty")
        if len(value) > get_settings().max_message_length:
            raise ValueError("message is too long")
        return value


class Source(BaseModel):
    title: str
    url: str
    retrieved_at: str | None = None


# An answer is sent as one JSON object per line: a start, the text in pieces, and an end.
# Without the end, the answer was cut (the frontend then offers to try again).
class AnswerStart(BaseModel):
    type: Literal["start"] = "start"
    category: Category
    sources: list[Source] = Field(default_factory=list[Source])


class AnswerText(BaseModel):
    type: Literal["text"] = "text"
    text: str


class AnswerEnd(BaseModel):
    type: Literal["end"] = "end"


AnswerEvent = AnswerStart | AnswerText | AnswerEnd
