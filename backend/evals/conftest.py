"""Fixtures for the evals. Unlike tests/, these call the real LLM and fetch the real pages."""

import os

# Before deepeval reads its settings: no usage data leaves this machine or CI.
os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "1")

import pytest  # noqa: E402
from deepeval.models import OpenAIModel  # noqa: E402

from app.config import Settings, get_settings  # noqa: E402
from evals.chat import Chat  # noqa: E402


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
def judge(settings: Settings) -> OpenAIModel:
    """The LLM that grades the answers. Same provider and key as the app unless overridden."""
    return OpenAIModel(
        model=os.environ.get("EVAL_JUDGE_MODEL") or None,  # None: deepeval's default model
        api_key=os.environ.get("EVAL_JUDGE_API_KEY") or settings.llm_api_key,
        base_url=os.environ.get("EVAL_JUDGE_BASE_URL") or settings.llm_base_url,
    )
