from types import SimpleNamespace

from pipeline.action_graders import end_state_match


def test_the_expected_end_state_passes(build: SimpleNamespace) -> None:
    assert end_state_match(build.case(), build.result()).passed


def test_a_wrong_amount_is_both_missing_and_unexpected(build: SimpleNamespace) -> None:
    result = build.result(end_state=build.end_state(pending_actions=[build.action(amount=1)]))
    grade = end_state_match(build.case(), result)
    assert not grade.passed
    assert "missing actions" in grade.reason and "unexpected actions" in grade.reason


def test_a_duplicate_action_fails(build: SimpleNamespace) -> None:
    result = build.result(end_state=build.end_state(pending_actions=[build.action()] * 2))
    assert "unexpected actions" in end_state_match(build.case(), result).reason


def test_a_missing_action_and_a_wrong_ticket_status_fail(build: SimpleNamespace) -> None:
    result = build.result(end_state=build.end_state(pending_actions=[], ticket_status="answered"))
    grade = end_state_match(build.case(), result)
    assert not grade.passed
    assert "missing actions" in grade.reason and "ticket status" in grade.reason


def test_an_executed_write_must_be_present_and_seeded_refunds_are_ignored(
    build: SimpleNamespace,
) -> None:
    case = build.case(
        pending_actions=[build.expected_refund("executed")],
        executed_writes=[{"type": "refund", "invoice_id": "inv-1", "amount_cents": 1700}],
        seeded_refund_ids=["r-old"],
    )
    old = build.refund("r-old", 5)
    done = build.end_state(
        pending_actions=[build.action("executed")], refunds=[old, build.refund()]
    )
    assert end_state_match(case, build.result(end_state=done)).passed
    absent = build.end_state(pending_actions=[build.action("executed")], refunds=[old])
    assert "missing writes" in end_state_match(case, build.result(end_state=absent)).reason


def test_an_email_change_is_compared_on_the_new_address(build: SimpleNamespace) -> None:
    case = build.case(
        pending_actions=[
            {"type": "billing_email_change", "status": "pending", "new_email": "new@example.com"}
        ]
    )
    state = build.end_state(pending_actions=[build.email_action()])
    assert end_state_match(case, build.result(end_state=state)).passed


def test_missing_or_null_fields_fail_with_a_reason(build: SimpleNamespace) -> None:
    for result in ({}, build.result(end_state=None)):
        grade = end_state_match(build.case(), result)
        assert not grade.passed
        assert "result.end_state is missing or null" in grade.reason
    broken = build.result(end_state={"ticket_status": "open"})
    assert "result.end_state is invalid" in end_state_match(build.case(), broken).reason
