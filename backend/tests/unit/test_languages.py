"""Every per-language map and file has exactly the languages in LanguageCode.

pyright does not check which keys a dict[LanguageCode, str] has, so these tests do. They
also tie the frontend to the backend: its translation files and its LANGUAGES list.
(golden.json is checked when it loads, in tests/unit/test_golden_set.py.)
"""

import re
from pathlib import Path

import pytest

from app.llm.prompts import LANGUAGE_NAMES
from app.schemas.chat import LANGUAGES
from app.services.scope import OUT_OF_SCOPE_REPLY

I18N = Path(__file__).resolve().parents[3] / "frontend" / "src" / "i18n"


@pytest.mark.parametrize(
    "keys",
    [
        pytest.param(list(LANGUAGE_NAMES), id="LANGUAGE_NAMES"),
        pytest.param(list(OUT_OF_SCOPE_REPLY), id="OUT_OF_SCOPE_REPLY"),
    ],
)
def test_backend_map_has_every_language(keys: list[str]) -> None:
    assert sorted(keys) == sorted(LANGUAGES)


def test_frontend_has_one_translation_file_per_language() -> None:
    assert sorted(path.stem for path in I18N.glob("*.json")) == sorted(LANGUAGES)


def test_frontend_language_list_matches() -> None:
    codes = re.findall(r'\bcode: "([^"]+)"', (I18N / "index.ts").read_text())
    assert sorted(codes) == sorted(LANGUAGES)
