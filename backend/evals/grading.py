"""Turns an answer into what DeepEval grades: reusable by any eval, not only the golden set."""

from deepeval.metrics import GEval
from deepeval.models import DeepEvalBaseLLM
from deepeval.test_case import LLMTestCase, SingleTurnParams

from app.llm.prompts import LANGUAGE_NAMES
from app.schemas.chat import LanguageCode
from evals.cases import GoldenCase
from evals.chat import Answer

PASS_SCORE = 0.7


def category_mismatch(case: GoldenCase, answer: Answer) -> str | None:
    """The deterministic check, no judge needed: why the category is wrong, or None."""
    actual = answer.response.category
    if case.expected_category is None or actual == case.expected_category:
        return None
    return f"scope check gave category {actual!r}, expected {case.expected_category!r}"


def to_test_case(case: GoldenCase, answer: Answer) -> LLMTestCase:
    """What the judge sees, plus the official text the LLM was given (kept in the results)."""
    context = answer.context.text if answer.context else None
    return LLMTestCase(
        name=case.id,
        input=case.input,
        actual_output=answer.response.answer,
        retrieval_context=[context] if context else None,
    )


def with_language(criteria: str, language: LanguageCode) -> str:
    """Every answer must be written in the language the user chose."""
    return f"{criteria} The answer is written in {LANGUAGE_NAMES[language]}."


def criteria_metric(criteria: str, judge: DeepEvalBaseLLM) -> GEval:
    """One judge LLM call that scores the answer against the criteria, from 0 to 1."""
    return GEval(
        name="Golden criteria",
        criteria=criteria,
        evaluation_params=[SingleTurnParams.INPUT, SingleTurnParams.ACTUAL_OUTPUT],
        model=judge,
        threshold=PASS_SCORE,
    )
