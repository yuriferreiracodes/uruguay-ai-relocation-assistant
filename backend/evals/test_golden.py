"""Runs every golden case, in every eval language, through the real chat pipeline and grades it.

Run: DEEPEVAL_TELEMETRY_OPT_OUT=1 uv run --group evals --env-file ../.env deepeval test run evals/
The expected categories are deterministic, so tests/unit/test_golden_set.py checks them.
"""

import asyncio
import warnings

import pytest
from deepeval import assert_test
from deepeval.models import OpenAIModel

from evals.cases import GoldenCase, load_cases
from evals.chat import Chat
from evals.grading import criteria_metric, to_test_case, unfetched_sources, with_language

CASES = load_cases()


@pytest.mark.parametrize("case", CASES, ids=[case.id for case in CASES])
def test_golden_case(
    case: GoldenCase, chat: Chat, judge: OpenAIModel, runner: asyncio.Runner
) -> None:
    answer = runner.run(chat.ask(case.language, case.input))

    if unfetched := unfetched_sources(answer):
        warnings.warn(f"{case.id}: graded without official pages {unfetched}", stacklevel=1)

    metric = criteria_metric(with_language(case.criteria, case.language), judge)
    assert_test(to_test_case(case, answer), [metric])
