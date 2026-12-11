"""The deterministic half of the golden set: runs in CI, with no LLM and no deepeval."""

import json
from pathlib import Path

import pytest

from app.schemas.chat import LANGUAGES
from app.services.scope import classify
from evals.cases import GoldenCase, load_cases


def _cases_or_empty() -> list[GoldenCase]:
    # A broken golden.json must not stop the whole run at collection:
    # test_golden_set_loads reports it, and the other tests still run.
    try:
        return load_cases()
    except ValueError:  # pydantic's ValidationError is a ValueError too
        return []


CASES = _cases_or_empty()


def test_golden_set_loads() -> None:
    load_cases()


# The scope keywords match "cidadania", "citoyenneté" and "cittadinanza" but not the words
# for the person, so these go to the LLM as general_uruguay, without the citizenship pages.
# strict: once the keywords are fixed, these pass and the run fails until they leave here.
SCOPE_MISSES = {
    "citizenship-is-not-nationality-pt-BR",
    "citizenship-is-not-nationality-fr",
    "citizenship-is-not-nationality-it",
}


def _category_params() -> list[object]:
    return [
        pytest.param(
            case,
            id=case.id,
            marks=[pytest.mark.xfail(strict=True, reason="scope keyword gap")]
            if case.id in SCOPE_MISSES
            else [],
        )
        for case in CASES
        if case.expected_category is not None
    ]


@pytest.mark.parametrize("case", _category_params())
def test_scope_check_gives_the_expected_category(case: GoldenCase) -> None:
    assert classify(case.input) == case.expected_category


def _write(tmp_path: Path, entries: list[dict[str, object]]) -> Path:
    path = tmp_path / "golden.json"
    path.write_text(json.dumps(entries))
    return path


def _entry(entry_id: str = "x", **inputs: str) -> dict[str, object]:
    return {
        "id": entry_id,
        "inputs": inputs or dict.fromkeys(LANGUAGES, "q"),
        "criteria": "c",
    }


def test_an_entry_missing_a_language_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="missing languages"):
        load_cases(_write(tmp_path, [_entry(en="q")]))


def test_duplicate_ids_are_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="duplicate case ids"):
        load_cases(_write(tmp_path, [_entry(), _entry()]))
