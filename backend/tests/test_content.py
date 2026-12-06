import pytest
from pydantic import ValidationError

from deutsch_hub.content.schemas import Card, GapExercise, LibraryText, OrderExercise
from deutsch_hub.content.validate import validate


def test_repository_content_is_valid():
    assert validate() == []


def test_noun_card_needs_article_and_plural():
    with pytest.raises(ValidationError, match="gender, plural"):
        Card(id="x-tisch", deck="vocab", kind="noun", lemma="Tisch", es="mesa")


def test_gap_count_must_match_answers():
    with pytest.raises(ValidationError, match="gaps"):
        GapExercise(id="g-1", type="gap", prompt="Completa", text="___ und ___", answers=[["a"]], explanation="explicación larga")


def test_order_solution_must_use_exactly_the_tokens():
    with pytest.raises(ValidationError, match="tokens"):
        OrderExercise(id="o-1", type="order", prompt="Ordena", tokens=["Ich", "gehe"], solutions=["Ich gehe heim."], explanation="explicación larga")
    ok = OrderExercise(id="o-2", type="order", prompt="Ordena", tokens=["gehe", "Ich", "nach Hause"], solutions=["Ich gehe nach Hause."], explanation="explicación larga")
    assert ok.solutions


def test_text_requires_license_and_source_url():
    with pytest.raises(ValidationError):
        LibraryText(id="t-1", title="T", author="A", level="A2", kind="original", description="d", paragraphs=["Hallo."])
    with pytest.raises(ValidationError):
        LibraryText(id="t-1", title="T", author="A", level="A2", kind="original", description="d", paragraphs=["Hallo."], license="PD", source_url="no-url")


def test_unknown_keys_are_rejected():
    with pytest.raises(ValidationError):
        Card(id="x-r", deck="grammar", kind="rule", front="f", back="b", colour="red")
