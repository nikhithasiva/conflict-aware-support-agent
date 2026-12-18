from collections.abc import Callable

from evalkit.graders import citation_expected
from evalkit.models import Case

EXPECTED = {"expected_articles": ["data-export", "plans-and-pricing"]}


def test_passes_when_at_least_one_expected_article_is_cited(make_case: Callable[..., Case]) -> None:
    assert citation_expected(make_case(EXPECTED), {"citations": ["x", "data-export"]}).passed


def test_fails_when_no_expected_article_is_cited(make_case: Callable[..., Case]) -> None:
    grade = citation_expected(make_case(EXPECTED), {"citations": ["x"]})
    assert not grade.passed
    assert "x" in grade.reason


def test_fails_when_citations_are_empty(make_case: Callable[..., Case]) -> None:
    assert not citation_expected(make_case(EXPECTED), {"citations": []}).passed


def test_fails_with_reason_on_missing_fields(make_case: Callable[..., Case]) -> None:
    assert not citation_expected(make_case(EXPECTED), {}).passed
    assert not citation_expected(make_case(EXPECTED), {"citations": "data-export"}).passed
    assert not citation_expected(make_case({}), {"citations": ["x"]}).passed
