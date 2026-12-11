"""Runs every golden case, in every eval language, through the real chat pipeline and grades it.

Run: uv run --group evals --env-file ../.env deepeval test run evals/
"""

import asyncio

import pytest
from deepeval import assert_test
from deepeval.models import OpenAIModel

from evals.cases import GoldenCase, load_cases
from evals.chat import Chat
from evals.grading import category_mismatch, criteria_metric, to_test_case, with_language

CASES = load_cases()


@pytest.mark.parametrize("case", CASES, ids=[case.id for case in CASES])
def test_golden_case(case: GoldenCase, chat: Chat, judge: OpenAIModel) -> None:
    answer = asyncio.run(chat.ask(case.language, case.input))

    # Both checks always run, so a wrong category never hides the judge's score.
    problems = [problem for problem in [category_mismatch(case, answer)] if problem]
    metric = criteria_metric(with_language(case.criteria, case.language), judge)
    try:
        assert_test(to_test_case(case, answer), [metric])
    except AssertionError as error:
        problems.append(str(error))
    assert not problems, "\n".join(problems)
