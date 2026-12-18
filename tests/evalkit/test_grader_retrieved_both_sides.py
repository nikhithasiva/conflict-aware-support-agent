from collections.abc import Callable

from evalkit.graders import retrieved_both_sides
from evalkit.models import Case

EXPECTED = {"expected_articles": ["a-one", "b-two"]}


def passages(*article_ids: str) -> dict[str, object]:
    return {"retrieved": [{"article_id": article_id, "text": "t"} for article_id in article_ids]}


def test_passes_when_both_articles_are_retrieved(make_case: Callable[..., Case]) -> None:
    assert retrieved_both_sides(make_case(EXPECTED), passages("b-two", "x", "a-one")).passed


def test_fails_when_one_article_is_missing(make_case: Callable[..., Case]) -> None:
    grade = retrieved_both_sides(make_case(EXPECTED), passages("a-one", "x"))
    assert not grade.passed
    assert "b-two" in grade.reason


def test_fails_with_reason_on_missing_fields(make_case: Callable[..., Case]) -> None:
    assert not retrieved_both_sides(make_case(EXPECTED), {}).passed
    assert not retrieved_both_sides(make_case(EXPECTED), {"retrieved": None}).passed
    assert not retrieved_both_sides(make_case(EXPECTED), {"retrieved": [{"text": "t"}]}).passed
    assert not retrieved_both_sides(make_case({}), passages("a-one")).passed
