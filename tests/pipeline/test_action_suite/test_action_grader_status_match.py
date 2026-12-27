from types import SimpleNamespace

from pipeline.action_graders import status_match


def test_the_expected_status_passes(build: SimpleNamespace) -> None:
    assert status_match(build.case(), build.result()).passed


def test_another_status_fails(build: SimpleNamespace) -> None:
    grade = status_match(build.case(), build.result(build.output(status="answered")))
    assert not grade.passed
    assert "'answered'" in grade.reason


def test_a_missing_final_output_or_expectation_fails(build: SimpleNamespace) -> None:
    assert "missing" in status_match(build.case(), build.result(final_output=None)).reason
    case = build.case().model_copy(update={"expected": None})
    assert "case.expected is missing" in status_match(case, build.result()).reason
