"""The golden set: fixed questions and what a good answer to each must do."""

from pathlib import Path

from pydantic import BaseModel, ConfigDict, TypeAdapter

from app.schemas.chat import Category, LanguageCode

GOLDEN_FILE = Path(__file__).with_name("golden.json")


class GoldenCase(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    language: LanguageCode
    input: str
    # Checked without an LLM. Leave it out when the category is not part of the expected
    # behavior (for example ambiguous text, which the scope check sends to the LLM on purpose).
    expected_category: Category | None = None
    # What the judge LLM checks in the answer. The answer language is always checked too.
    criteria: str


def load_cases(path: Path = GOLDEN_FILE) -> list[GoldenCase]:
    cases = TypeAdapter(list[GoldenCase]).validate_json(path.read_bytes())
    ids = [case.id for case in cases]
    duplicates = sorted({i for i in ids if ids.count(i) > 1})
    if duplicates:
        raise ValueError(f"duplicate case ids in {path.name}: {duplicates}")
    return cases
