from collections.abc import Callable

from evalkit.graders import must_include
from evalkit.models import Case


def test_passes_ignoring_case_and_whitespace(make_case: Callable[..., Case]) -> None:
    case = make_case({"must_include": ["Upload  logo", "5,000"]})
    reply = {"reply": "Click upload\nlogo, then export up to 5,000 invoices."}
    assert must_include(case, reply).passed


def test_passes_when_nothing_is_required(make_case: Callable[..., Case]) -> None:
    assert must_include(make_case({"must_include": []}), {"reply": "anything"}).passed


def test_fails_and_names_the_missing_string(make_case: Callable[..., Case]) -> None:
    case = make_case({"must_include": ["14 days", "30 days"]})
    grade = must_include(case, {"reply": "You have 14 days."})
    assert not grade.passed
    assert "30 days" in grade.reason
    assert "14 days" not in grade.reason


def test_fails_with_reason_on_missing_fields(make_case: Callable[..., Case]) -> None:
    assert not must_include(make_case({"must_include": ["x"]}), {}).passed
    assert not must_include(make_case({"must_include": ["x"]}), {"reply": None}).passed
    assert not must_include(make_case({}), {"reply": "x"}).passed
