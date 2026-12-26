"""Approving executes, rejecting only marks, and only a supervisor may do either."""

import sqlite3

import pytest

from mcp_server.approvals import approve_action, reject_action
from mcp_server.errors import ErrorCode
from mcp_server.models import ProposeBillingEmailChangeRequest, ProposeRefundRequest
from mcp_server.service import HelpDesk
from store import repo
from store.clock import Clock
from store.models import InvoiceStatus, PolicyCheck, Refund, RefundStatus, Role

CLOCK = Clock.fixed("2026-06-07T09:00:00Z")


def propose_refund(desk: HelpDesk, connection: sqlite3.Connection, amount_cents: int = 3900) -> str:
    if not connection.execute("SELECT 1 FROM policy_checks WHERE id = 'pc-001'").fetchone():
        repo.insert_policy_check(
            connection,
            PolicyCheck(
                id="pc-001",
                ticket_id="tk-001",
                question="Refund?",
                verdict="consistent",
                claims=[],
                created_at="2026-06-06T09:30:00Z",
            ),
        )
    request = ProposeRefundRequest(
        ticket_id="tk-001",
        invoice_id="inv-205",
        amount_cents=amount_cents,
        policy_check_id="pc-001",
        reason="Charged after cancelling.",
        idempotency_key=f"p-{amount_cents}",
    )
    return desk.propose_refund(request).unwrap().action_id


def decisions(connection: sqlite3.Connection) -> list[tuple[str, str, str]]:
    return [
        (entry.tool, entry.role, entry.result_status)
        for entry in repo.list_audit_entries(connection)
        if entry.tool.endswith("_action")
    ]


@pytest.mark.parametrize(
    ("amount", "status"),
    [(3900, InvoiceStatus.REFUNDED), (1000, InvoiceStatus.PARTIALLY_REFUNDED)],
)
def test_approving_a_refund_executes_it_with_two_audit_rows(
    desk: HelpDesk, connection: sqlite3.Connection, amount: int, status: InvoiceStatus
) -> None:
    action_id = propose_refund(desk, connection, amount)

    data = approve_action(connection, action_id, "sam", Role.SUPERVISOR, CLOCK).unwrap()

    action = repo.get_pending_action(connection, action_id)
    record = repo.get_invoice_with_refunds(connection, "inv-205")
    assert (action.status, action.decided_by) == ("executed", "sam")
    assert [(r.id, r.amount_cents, r.status) for r in record.refunds] == [
        (data.refund_id, amount, "completed")
    ]
    assert record.invoice.status is status
    assert decisions(connection) == [
        ("approve_action", "supervisor", "ok"),
        ("execute_action", "supervisor", "ok"),
    ]


def test_approving_an_email_change_updates_the_customer(
    desk: HelpDesk, connection: sqlite3.Connection
) -> None:
    request = ProposeBillingEmailChangeRequest(
        ticket_id="tk-001", new_email="books@example.net", reason="Asked.", idempotency_key="e-1"
    )
    action_id = desk.propose_billing_email_change(request).unwrap().action_id

    assert approve_action(connection, action_id, "sam", Role.SUPERVISOR, CLOCK).ok
    assert repo.get_customer(connection, "cus-001").email == "books@example.net"
    assert repo.get_pending_action(connection, action_id).status == "executed"


def test_rejecting_changes_only_the_action(desk: HelpDesk, connection: sqlite3.Connection) -> None:
    action_id = propose_refund(desk, connection)
    ticket = repo.get_ticket(connection, "tk-001")

    assert reject_action(connection, action_id, "sam", Role.SUPERVISOR, CLOCK).ok

    assert repo.get_pending_action(connection, action_id).status == "rejected"
    assert repo.get_invoice_with_refunds(connection, "inv-205").refunds == []
    assert repo.get_ticket(connection, "tk-001") == ticket
    assert decisions(connection) == [("reject_action", "supervisor", "ok")]


@pytest.mark.parametrize("decide", [approve_action, reject_action])
def test_only_a_supervisor_may_decide(
    desk: HelpDesk, connection: sqlite3.Connection, decide: object
) -> None:
    action_id = propose_refund(desk, connection)
    for target in (action_id, "a-999"):
        result = decide(connection, target, "bot", Role.AGENT, CLOCK)  # type: ignore[operator]
        assert result.error.code == ErrorCode.FORBIDDEN
    assert repo.get_pending_action(connection, action_id).status == "pending"
    assert [status for _, _, status in decisions(connection)] == ["forbidden", "forbidden"]


def test_an_action_is_decided_once(desk: HelpDesk, connection: sqlite3.Connection) -> None:
    action_id = propose_refund(desk, connection)
    assert approve_action(connection, action_id, "sam", Role.SUPERVISOR, CLOCK).ok
    for decide in (approve_action, reject_action):
        result = decide(connection, action_id, "sam", Role.SUPERVISOR, CLOCK)
        assert result.error is not None and result.error.code == "already_decided"
    assert len(repo.get_invoice_with_refunds(connection, "inv-205").refunds) == 1
    unknown = approve_action(connection, "a-999", "sam", Role.SUPERVISOR, CLOCK)
    assert unknown.error is not None and unknown.error.code == "not_found"


def test_the_cap_is_checked_again_at_execution(
    desk: HelpDesk, connection: sqlite3.Connection
) -> None:
    action_id = propose_refund(desk, connection)
    repo.insert_refund(
        connection,
        Refund(
            id="ref-100",
            invoice_id="inv-205",
            amount_cents=100,
            status=RefundStatus.COMPLETED,
            created_at="2026-06-06T12:00:00Z",
        ),
    )

    result = approve_action(connection, action_id, "sam", Role.SUPERVISOR, CLOCK)

    assert result.error is not None and result.error.code == "amount_exceeds_refundable"
    assert repo.get_pending_action(connection, action_id).status == "pending"
    assert len(repo.get_invoice_with_refunds(connection, "inv-205").refunds) == 1
    assert decisions(connection) == [("approve_action", "supervisor", "amount_exceeds_refundable")]


def test_a_failure_during_execution_changes_nothing(
    desk: HelpDesk, connection: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    action_id = propose_refund(desk, connection)

    def explode(*_: object) -> None:
        raise RuntimeError("disk full")

    monkeypatch.setattr(repo, "set_invoice_status", explode)
    result = approve_action(connection, action_id, "sam", Role.SUPERVISOR, CLOCK)

    assert result.error is not None and result.error.code == "internal_error"
    assert repo.get_invoice_with_refunds(connection, "inv-205").refunds == []
    assert repo.get_pending_action(connection, action_id).status == "pending"
    assert decisions(connection) == [("approve_action", "supervisor", "internal_error")]
