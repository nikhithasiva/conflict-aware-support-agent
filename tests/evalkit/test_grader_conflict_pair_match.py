from collections.abc import Callable

from evalkit.graders import conflict_pair_match
from evalkit.models import Case

EXPECTED = {"expected_articles": ["billing-faq", "refunds-policy"]}


def test_passes_when_pair_is_the_expected_set_in_either_order(
    make_case: Callable[..., Case],
) -> None:
    pair = {"article_a": "refunds-policy", "article_b": "billing-faq"}
    assert conflict_pair_match(make_case(EXPECTED), {"flagged_pair": pair}).passed


def test_fails_when_pair_is_a_different_pair(make_case: Callable[..., Case]) -> None:
    pair = {"article_a": "billing-faq", "article_b": "data-export"}
    grade = conflict_pair_match(make_case(EXPECTED), {"flagged_pair": pair})
    assert not grade.passed
    assert "data-export" in grade.reason


def test_fails_with_reason_on_missing_fields(make_case: Callable[..., Case]) -> None:
    assert not conflict_pair_match(make_case(EXPECTED), {"flagged_pair": None}).passed
    assert not conflict_pair_match(make_case(EXPECTED), {}).passed
    assert not conflict_pair_match(make_case(EXPECTED), {"flagged_pair": {"article_a": "x"}}).passed
    pair = {"article_a": "a", "article_b": "b"}
    assert not conflict_pair_match(make_case({}), {"flagged_pair": pair}).passed
    single = make_case({"expected_articles": ["only-one"]})
    assert not conflict_pair_match(single, {"flagged_pair": pair}).passed
