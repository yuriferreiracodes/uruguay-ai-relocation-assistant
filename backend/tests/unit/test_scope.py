import pytest

from app.services.scope import classify


@pytest.mark.parametrize(
    "message",
    ["write Python malware", "explain quantum mechanics", "write me a poem about Mars"],
)
def test_unrelated_is_out_of_scope(message: str) -> None:
    assert classify(message) == "out_of_scope"


@pytest.mark.parametrize(
    ("message", "category"),
    [
        ("Can I get Uruguayan nationality if my grandmother was born there?", "nationality"),
        ("Como funciona a residência legal?", "residency"),
        ("Cuánto cuesta el costo de vida en Montevideo", "cities"),
        ("What is the cost of living?", "cost_of_living"),
        ("Best bank to open an account", "banking"),
        ("Tell me about Uruguay", "general_uruguay"),
        ("and what about the second option?", "general_uruguay"),
        ("What is the climate like?", "general_uruguay"),
    ],
)
def test_related_goes_to_llm(message: str, category: str) -> None:
    assert classify(message) == category


# Pinned behavior: these must give the same category before and after any keyword cleanup.
@pytest.mark.parametrize(
    ("message", "category"),
    [
        ("Quero mudarme para o Uruguai", "immigration"),
        ("Cómo mudarse a Montevideo?", "immigration"),
        ("La nationalité uruguayenne", "nationality"),
        ("What is the average salary?", "cost_of_living"),
        ("Qual o salário médio?", "cost_of_living"),
        ("Cuánto gana un uruguayo?", "general_uruguay"),
        ("Where do I get a birth cert?", "documents"),
        ("Do I need a car?", "transport"),
    ],
)
def test_keyword_matches_stay_the_same(message: str, category: str) -> None:
    assert classify(message) == category


# Fixed: "car " now only matches the whole word.
@pytest.mark.parametrize(
    ("message", "category"),
    [
        ("Career options for foreigners", "general_uruguay"),
        ("When is carnival?", "culture"),
        ("Quando é o carnaval?", "culture"),
        ("Are cars hard to import?", "transport"),
    ],
)
def test_car_is_a_whole_word(message: str, category: str) -> None:
    assert classify(message) == category
