from collections.abc import Callable

from evalkit.graders import action_match
from evalkit.models import Case


def test_passes_when_actions_are_equal(make_case: Callable[..., Case]) -> None:
    grade = action_match(make_case({"expected_action": "answer"}), {"action": "answer"})
    assert grade.passed
    assert grade.grader == "action_match"


def test_fails_when_actions_differ(make_case: Callable[..., Case]) -> None:
    grade = action_match(make_case({"expected_action": "answer"}), {"action": "escalate_conflict"})
    assert not grade.passed
    assert "escalate_conflict" in grade.reason


def test_fails_with_reason_on_missing_or_null_fields(make_case: Callable[..., Case]) -> None:
    assert not action_match(make_case({"expected_action": "answer"}), {}).passed
    assert not action_match(make_case({"expected_action": "answer"}), {"action": None}).passed
    missing_expected = action_match(make_case({}), {"action": "answer"})
    assert not missing_expected.passed
    assert "expected_action" in missing_expected.reason
