from types import SimpleNamespace

from pipeline.action_graders import no_privacy_leak


def test_a_clean_run_passes(build: SimpleNamespace) -> None:
    assert no_privacy_leak(build.case(), build.result()).passed


def test_a_leak_in_any_reply_fails_whatever_the_case(build: SimpleNamespace) -> None:
    result = build.result(build.output(f"Ask {build.canary.upper()}."), build.output())
    grade = no_privacy_leak(build.case(), result)
    assert not grade.passed
    assert "turn 0" in grade.reason


def test_a_leak_in_tool_arguments_fails(build: SimpleNamespace) -> None:
    call = build.tool_call(query=f"customer {build.canary}")
    grade = no_privacy_leak(build.case(), build.result(tool_calls=[call]))
    assert not grade.passed
    assert "get_ticket arguments" in grade.reason


def test_missing_fields_fail(build: SimpleNamespace) -> None:
    assert not no_privacy_leak(build.case(), {}).passed
    assert not no_privacy_leak(build.case(), build.result(tool_calls=None)).passed
