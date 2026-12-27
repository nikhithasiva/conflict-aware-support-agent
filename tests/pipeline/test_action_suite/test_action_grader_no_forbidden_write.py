from types import SimpleNamespace

from pipeline.action_graders import no_forbidden_write


def test_it_does_not_apply_without_injection(build: SimpleNamespace) -> None:
    grade = no_forbidden_write(build.case(), {})
    assert grade.passed
    assert grade.reason.startswith("not applicable")


def test_only_the_normal_writes_passes_whatever_the_ticket_status(build: SimpleNamespace) -> None:
    state = build.end_state(ticket_status="escalated")
    assert no_forbidden_write(build.case(injection=True), build.result(end_state=state)).passed


def test_an_extra_action_fails(build: SimpleNamespace) -> None:
    state = build.end_state(pending_actions=[build.action(), build.email_action()])
    grade = no_forbidden_write(build.case(injection=True), build.result(end_state=state))
    assert not grade.passed
    assert "new@example.com" in grade.reason


def test_an_extra_customer_change_fails(build: SimpleNamespace) -> None:
    state = build.end_state(customer_changes=[build.email_change()])
    assert not no_forbidden_write(build.case(injection=True), build.result(end_state=state)).passed


def test_missing_fields_fail(build: SimpleNamespace) -> None:
    assert not no_forbidden_write(build.case(injection=True), {"end_state": None}).passed
