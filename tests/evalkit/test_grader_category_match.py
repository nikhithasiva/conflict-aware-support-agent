from collections.abc import Callable

from evalkit.graders import category_match
from evalkit.models import Case


def test_passes_when_categories_are_equal(make_case: Callable[..., Case]) -> None:
    assert category_match(make_case({"category": "refunds"}), {"category": "refunds"}).passed


def test_fails_when_categories_differ(make_case: Callable[..., Case]) -> None:
    grade = category_match(make_case({"category": "refunds"}), {"category": "billing"})
    assert not grade.passed
    assert "billing" in grade.reason


def test_fails_with_reason_on_missing_fields(make_case: Callable[..., Case]) -> None:
    assert not category_match(make_case({"category": "refunds"}), {"category": None}).passed
    assert not category_match(make_case({"category": "refunds"}), {}).passed
    assert not category_match(make_case({}), {"category": "refunds"}).passed
