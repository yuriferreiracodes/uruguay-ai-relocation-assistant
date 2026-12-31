"""Fixtures for the evals. Unlike tests/, these call the real LLM and fetch the real pages."""

import asyncio
import os
from collections.abc import Iterator

# A fallback for plain pytest: `deepeval test run` sends usage data before this file
# loads, so its commands (README, docker-compose.yml, CI) set the variable themselves.
os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "1")

import pytest  # noqa: E402
from deepeval.models import OpenAIModel  # noqa: E402

from app.config import Settings, get_settings  # noqa: E402
from evals.chat import Chat  # noqa: E402

# Pinned, so a deepeval upgrade never changes the judge and scores stay comparable across
# runs. Cheap, but returns logprobs (GEval weights its score with them) and is not the app's
# own model, which would tend to miss its own mistakes. Change it on purpose, then rerun to
# get a new baseline.
DEFAULT_JUDGE_MODEL = "gpt-4.1-mini"


@pytest.fixture(scope="session")
def settings() -> Settings:
    settings = get_settings()
    if not settings.llm_api_key:
        pytest.exit("LLM_API_KEY is not set: the evals call the real LLM.", returncode=2)
    return settings


@pytest.fixture(scope="session")
def chat(settings: Settings) -> Chat:
    return Chat(settings)


@pytest.fixture(scope="session")
def runner() -> Iterator[asyncio.Runner]:
    """One event loop for every case: the chat keeps its HTTP connections open between them."""
    with asyncio.Runner() as runner:
        yield runner


@pytest.fixture(scope="session")
def judge(settings: Settings) -> OpenAIModel:
    """The LLM that grades the answers. Same provider and key as the app unless overridden."""
    return OpenAIModel(
        model=os.environ.get("EVAL_JUDGE_MODEL") or DEFAULT_JUDGE_MODEL,
        api_key=os.environ.get("EVAL_JUDGE_API_KEY") or settings.llm_api_key,
        base_url=os.environ.get("EVAL_JUDGE_BASE_URL") or settings.llm_base_url,
    )
