"""Runs every golden case through the real chat pipeline and grades the answer.

Run: uv run --group evals --env-file ../.env deepeval test run evals/
"""

import asyncio

import pytest
from deepeval import assert_test
from deepeval.metrics import GEval
from deepeval.models import OpenAIModel
from deepeval.test_case import LLMTestCase, SingleTurnParams

from app.llm.prompts import LANGUAGE_NAMES
from evals.cases import GoldenCase, load_cases
from evals.chat import Chat

CASES = load_cases()
PASS_SCORE = 0.7


@pytest.mark.parametrize("case", CASES, ids=[case.id for case in CASES])
def test_golden_case(case: GoldenCase, chat: Chat, judge: OpenAIModel) -> None:
    answer = asyncio.run(chat.ask(case.language, case.input))

    # Deterministic part: no judge needed.
    if case.expected_category is not None:
        assert answer.response.category == case.expected_category

    # Judged part: one LLM call per case grades the answer against the criteria.
    context = answer.context.text if answer.context else None
    test_case = LLMTestCase(
        name=case.id,
        input=case.input,
        actual_output=answer.response.answer,
        retrieval_context=[context] if context else None,
    )
    criteria = f"{case.criteria} The answer is written in {LANGUAGE_NAMES[case.language]}."
    metric = GEval(
        name="Golden criteria",
        criteria=criteria,
        evaluation_params=[SingleTurnParams.INPUT, SingleTurnParams.ACTUAL_OUTPUT],
        model=judge,
        threshold=PASS_SCORE,
    )
    assert_test(test_case, [metric])
