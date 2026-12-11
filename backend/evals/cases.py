"""The golden set: fixed questions and what a good answer to each must do.

golden.json holds one entry per behavior, with the same question written in every eval
language. load_cases() expands it into one GoldenCase per (behavior, language), so a
behavior is checked in every language and its criteria are written only once.

No deepeval import here: tests/unit loads the golden set without the evals group.
"""

from collections import Counter
from pathlib import Path
from typing import cast, get_args

from pydantic import BaseModel, ConfigDict, TypeAdapter, model_validator

from app.schemas.chat import Category, LanguageCode

GOLDEN_FILE = Path(__file__).with_name("golden.json")

# Every language the app accepts, so a new one must be added to every entry. German is
# skipped: it is in LanguageCode by mistake and is not a supported language.
EVAL_LANGUAGES: tuple[LanguageCode, ...] = tuple(
    lang for lang in cast(tuple[LanguageCode, ...], get_args(LanguageCode)) if lang != "de"
)


class GoldenEntry(BaseModel):
    """One behavior, as written in golden.json."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    # The same question in every eval language.
    inputs: dict[LanguageCode, str]
    # The category the scope check must give every input. Checked by a unit test, without
    # an LLM. Leave it out when it is not part of the expected behavior (for example
    # ambiguous text, which the scope check sends to the LLM on purpose).
    expected_category: Category | None = None
    # What the judge LLM checks in the answer, in English whatever the question's language.
    # The answer language is always checked too.
    criteria: str

    @model_validator(mode="after")
    def _every_eval_language(self) -> "GoldenEntry":
        missing = [lang for lang in EVAL_LANGUAGES if lang not in self.inputs]
        extra = [lang for lang in self.inputs if lang not in EVAL_LANGUAGES]
        if missing or extra:
            raise ValueError(f"{self.id}: missing languages {missing}, unexpected {extra}")
        return self


class GoldenCase(BaseModel):
    """One question in one language: what a single eval test runs and grades."""

    model_config = ConfigDict(frozen=True)

    id: str  # "<entry id>-<language>", e.g. "unrelated-recipe-pt-BR"
    language: LanguageCode
    input: str
    expected_category: Category | None
    criteria: str


def expand(entry: GoldenEntry) -> list[GoldenCase]:
    """One case per eval language, in EVAL_LANGUAGES order."""
    return [
        GoldenCase(
            id=f"{entry.id}-{language}",
            language=language,
            input=entry.inputs[language],
            expected_category=entry.expected_category,
            criteria=entry.criteria,
        )
        for language in EVAL_LANGUAGES
    ]


def load_cases(path: Path = GOLDEN_FILE) -> list[GoldenCase]:
    entries = TypeAdapter(list[GoldenEntry]).validate_json(path.read_bytes())
    duplicates = sorted(i for i, n in Counter(e.id for e in entries).items() if n > 1)
    if duplicates:
        raise ValueError(f"duplicate case ids in {path.name}: {duplicates}")
    return [case for entry in entries for case in expand(entry)]
