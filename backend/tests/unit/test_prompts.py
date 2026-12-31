from datetime import UTC, datetime

from app.llm.prompts import build_system_prompt


def test_prompt_states_the_current_date() -> None:
    prompt = build_system_prompt("en", None, today="2026-10-04")
    assert "Today is 2026-10-04" in prompt


def test_prompt_defaults_to_today() -> None:
    assert datetime.now(UTC).strftime("%Y-%m-%d") in build_system_prompt("en", None)


def test_context_is_followed_by_the_rules_to_use_it() -> None:
    prompt = build_system_prompt("es", "Residencia legal: requisitos")
    context = prompt.index("Official context:\nResidencia legal: requisitos")
    assert context < prompt.index("How to use the official context above:")
    assert "How to use" not in build_system_prompt("es", None)
    assert "Spanish" in prompt
