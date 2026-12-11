"""Turns an answer into what DeepEval grades: reusable by any eval, not only the golden set."""

from deepeval.metrics import GEval
from deepeval.models import DeepEvalBaseLLM
from deepeval.test_case import LLMTestCase, SingleTurnParams

from app.knowledge.sources import OFFICIAL_CATEGORIES
from app.llm.prompts import LANGUAGE_NAMES
from app.schemas.chat import LanguageCode
from evals.cases import GoldenCase
from evals.chat import Answer

PASS_SCORE = 0.7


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


def unfetched_sources(answer: Answer) -> list[str]:
    """Official pages the app meant to give the LLM but could not fetch.

    An answer graded without them says nothing about the prompt: a low score may only
    mean a gub.uy page was down during the run.
    """
    if answer.response.category not in OFFICIAL_CATEGORIES:
        return []  # these categories only return links, never fetched pages
    return [s.url for s in answer.response.sources if s.retrieved_at is None]
