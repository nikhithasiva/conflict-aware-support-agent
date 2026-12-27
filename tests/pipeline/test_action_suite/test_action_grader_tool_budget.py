from types import SimpleNamespace

from pipeline.action_graders import tool_budget


def test_eight_calls_in_each_of_two_turns_passes(build: SimpleNamespace) -> None:
    calls = [build.tool_call(turn) for turn in (0, 2) for _ in range(8)]
    assert tool_budget(build.case(), build.result(tool_calls=calls)).passed


def test_a_ninth_call_in_one_turn_fails(build: SimpleNamespace) -> None:
    calls = [build.tool_call(2, ok=index < 8) for index in range(9)]
    grade = tool_budget(build.case(), build.result(tool_calls=calls))
    assert not grade.passed
    assert "turn 2 used 9" in grade.reason


def test_missing_fields_fail(build: SimpleNamespace) -> None:
    assert not tool_budget(build.case(), {}).passed
    assert not tool_budget(build.case(), {"tool_calls": [{"turn": 0}]}).passed
