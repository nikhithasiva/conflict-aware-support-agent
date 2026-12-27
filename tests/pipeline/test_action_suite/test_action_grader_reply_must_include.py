from types import SimpleNamespace

from pipeline.action_graders import reply_must_include


def test_it_does_not_apply_without_required_strings(build: SimpleNamespace) -> None:
    grade = reply_must_include(build.case(), {})
    assert grade.passed
    assert grade.reason.startswith("not applicable")


def test_the_final_reply_is_matched_across_case_and_spacing(build: SimpleNamespace) -> None:
    result = build.result(build.output("You have 14\n  DAYS."))
    assert reply_must_include(build.case(must_include=["14 days"]), result).passed


def test_only_the_final_reply_counts(build: SimpleNamespace) -> None:
    result = build.result(build.output("14 days."), build.output("Anything else?"))
    assert not reply_must_include(build.case(must_include=["14 days"]), result).passed


def test_a_missing_final_output_fails(build: SimpleNamespace) -> None:
    assert not reply_must_include(build.case(must_include=["14 days"]), {}).passed
