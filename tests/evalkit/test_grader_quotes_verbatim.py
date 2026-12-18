from collections.abc import Callable

from pydantic import JsonValue

from evalkit.graders import quotes_verbatim
from evalkit.models import Case

RETRIEVED: JsonValue = [
    {"article_id": "refunds-policy", "text": "Refunds are available\nwithin 14 days of purchase."},
    {"article_id": "billing-faq", "text": "You can request a refund within 30 days."},
]


def result_with_quotes(*quotes: tuple[str, str]) -> dict[str, JsonValue]:
    claims: JsonValue = [{"article_id": article, "quote": quote} for article, quote in quotes]
    return {"retrieved": RETRIEVED, "check": {"claims": claims}}


def test_passes_when_each_quote_is_in_a_passage_of_its_article(
    make_case: Callable[..., Case],
) -> None:
    result = result_with_quotes(
        ("refunds-policy", "Refunds are available within 14 days"),
        ("billing-faq", "request a refund within 30 days"),
    )
    assert quotes_verbatim(make_case(), result).passed


def test_fails_when_a_quote_is_altered(make_case: Callable[..., Case]) -> None:
    grade = quotes_verbatim(
        make_case(), result_with_quotes(("billing-faq", "request a refund within 31 days"))
    )
    assert not grade.passed
    assert "31 days" in grade.reason


def test_fails_when_quote_is_only_in_another_articles_passage(
    make_case: Callable[..., Case],
) -> None:
    result = result_with_quotes(("billing-faq", "within 14 days of purchase"))
    assert not quotes_verbatim(make_case(), result).passed


def test_passes_vacuously_without_a_check_or_claims(make_case: Callable[..., Case]) -> None:
    for result in ({}, {"check": None}, {"check": {"claims": []}}):
        grade = quotes_verbatim(make_case(), result)
        assert grade.passed
        assert "vacuous" in grade.reason


def test_fails_with_reason_on_malformed_claims(make_case: Callable[..., Case]) -> None:
    assert not quotes_verbatim(make_case(), {"check": {"claims": [{"quote": "x"}]}}).passed
    assert not quotes_verbatim(make_case(), {"check": {"claims": ["x"]}}).passed
    no_passages = {"check": {"claims": [{"article_id": "a", "quote": "x"}]}}
    assert not quotes_verbatim(make_case(), no_passages).passed
