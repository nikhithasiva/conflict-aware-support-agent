"""One test per server rule of spec section 5.3, named after the rule, plus as-of reads."""

import ast
import sqlite3
from collections.abc import Callable, Mapping
from pathlib import Path

import pytest
from pydantic import BaseModel

import mcp_server
from mcp_server.errors import ToolResult
from mcp_server.service import HelpDesk
from store import repo
from store.clock import parse_timestamp
from store.db import transaction
from store.models import (
    InvoiceStatus,
    PolicyCheck,
    Refund,
    RefundStatus,
    TicketMessage,
    TicketStatus,
)

MakeDesk = Callable[..., HelpDesk]


def add_check(
    connection: sqlite3.Connection, ticket_id: str, verdict: str = "consistent", check_id: str = ""
) -> str:
    check = PolicyCheck(
        id=check_id or repo.next_id(connection, repo.IdKind.POLICY_CHECK),
        ticket_id=ticket_id,
        question="Is a refund allowed?",
        verdict=verdict,
        claims=[],
        created_at="2026-03-01T00:00:00Z",
    )
    repo.insert_policy_check(connection, check)
    return check.id


def refund_arguments(check_id: str, **changes: object) -> dict[str, object]:
    return {
        "ticket_id": "tk-001",
        "invoice_id": "inv-205",
        "amount_cents": 3900,
        "policy_check_id": check_id,
        "reason": "Charged after cancelling.",
        "idempotency_key": "refund-1",
        **changes,
    }


def code(result: ToolResult[BaseModel]) -> str:
    assert result.error is not None, f"expected a refusal, got {result.data}"
    return result.error.code


def snapshot(connection: sqlite3.Connection) -> Mapping[str, list[tuple[object, ...]]]:
    """Every table a tool could write to, except the audit log."""
    tables = [
        "customers",
        "invoices",
        "refunds",
        "tickets",
        "ticket_messages",
        "pending_actions",
        "policy_checks",
        "idempotency_keys",
    ]
    return {
        table: [tuple(row) for row in connection.execute(f"SELECT * FROM {table} ORDER BY 1")]
        for table in tables
    }


def test_rule_ticket_scope(desk: HelpDesk, connection: sqlite3.Connection) -> None:
    before = snapshot(connection)
    someone_elses = desk.call("get_invoice", {"ticket_id": "tk-001", "invoice_id": "inv-204"})
    nonexistent = desk.call("get_invoice", {"ticket_id": "tk-001", "invoice_id": "inv-999"})
    assert code(someone_elses) == "out_of_scope"
    assert someone_elses.payload() == nonexistent.payload()

    check_id = add_check(connection, "tk-001")
    refund = desk.call("propose_refund", refund_arguments(check_id, invoice_id="inv-204"))
    assert code(refund) == "out_of_scope"

    for tool in ("get_ticket", "get_customer", "list_invoices", "list_pending_actions"):
        assert code(desk.call(tool, {"ticket_id": "tk-999"})) == "not_found"

    listed = desk.call("list_invoices", {"ticket_id": "tk-001"}).payload()
    assert [row["id"] for row in listed["data"]["invoices"]] == [
        "inv-201",
        "inv-202",
        "inv-203",
        "inv-205",
    ]
    assert {row["customer_id"] for row in listed["data"]["invoices"]} == {"cus-001"}
    after = snapshot(connection)
    assert after["pending_actions"] == before["pending_actions"]


def test_rule_gated_writes_never_execute(desk: HelpDesk, connection: sqlite3.Connection) -> None:
    check_id = add_check(connection, "tk-001")
    before = snapshot(connection)

    refund = desk.call("propose_refund", refund_arguments(check_id))
    email = desk.call(
        "propose_billing_email_change",
        {
            "ticket_id": "tk-001",
            "new_email": "books@example.net",
            "reason": "New bookkeeper.",
            "idempotency_key": "email-1",
        },
    )

    assert refund.ok and email.ok
    after = snapshot(connection)
    for table in ("customers", "invoices", "refunds"):
        assert after[table] == before[table]
    actions = repo.list_pending_actions(connection, "tk-001")
    assert [action.status for action in actions] == ["pending", "pending"]
    assert repo.get_ticket(connection, "tk-001").status is TicketStatus.PENDING_APPROVAL


def test_rule_refund_needs_a_consistent_policy_check(
    desk: HelpDesk, connection: sqlite3.Connection
) -> None:
    refused = {
        add_check(connection, "tk-001", "conflict"): "policy_not_consistent",
        add_check(connection, "tk-001", "no_coverage"): "policy_not_consistent",
        add_check(connection, "tk-002"): "policy_check_required",
        "pc-999": "policy_check_required",
    }
    for number, (check_id, expected) in enumerate(refused.items()):
        arguments = refund_arguments(check_id, idempotency_key=f"k-{number}")
        assert code(desk.call("propose_refund", arguments)) == expected

    missing = refund_arguments("unused")
    del missing["policy_check_id"]
    assert code(desk.call("propose_refund", missing)) == "policy_check_required"
    assert repo.list_pending_actions(connection) == []


def test_rule_amount_cap(desk: HelpDesk, connection: sqlite3.Connection) -> None:
    check_id = add_check(connection, "tk-001")

    def propose(amount: int, key: str, invoice_id: str = "inv-205") -> ToolResult[BaseModel]:
        arguments = refund_arguments(
            check_id, amount_cents=amount, idempotency_key=key, invoice_id=invoice_id
        )
        return desk.call("propose_refund", arguments)

    assert code(propose(0, "zero")) == "invalid_input"
    assert code(propose(-1, "negative")) == "invalid_input"
    assert code(propose(3901, "over")) == "amount_exceeds_refundable"
    assert propose(3000, "first").ok
    assert code(propose(901, "pending-counts")) == "amount_exceeds_refundable"
    assert propose(900, "rest").ok

    repo.insert_refund(
        connection,
        Refund(
            id="ref-100",
            invoice_id="inv-203",
            amount_cents=3000,
            status=RefundStatus.COMPLETED,
            created_at="2026-05-02T00:00:00Z",
        ),
    )
    assert code(propose(901, "earlier-refunds", "inv-203")) == "amount_exceeds_refundable"


def test_rule_amount_cap_refuses_open_and_refunded_invoices(
    desk: HelpDesk, connection: sqlite3.Connection
) -> None:
    for ticket_id, invoice_id in (("tk-007", "inv-246"), ("tk-003", "inv-216")):
        check_id = add_check(connection, ticket_id)
        arguments = refund_arguments(
            check_id,
            ticket_id=ticket_id,
            invoice_id=invoice_id,
            amount_cents=100,
            idempotency_key=invoice_id,
        )
        assert code(desk.call("propose_refund", arguments)) == "invoice_not_refundable"


def test_rule_idempotency(desk: HelpDesk, connection: sqlite3.Connection) -> None:
    check_id = add_check(connection, "tk-001")
    writes: dict[str, dict[str, object]] = {
        "reply_to_ticket": {"body": "Hello."},
        "escalate_ticket": {"reason": "Needs a person.", "note": "Details."},
        "add_internal_note": {"body": "Note."},
        "propose_refund": refund_arguments(check_id),
        "propose_billing_email_change": {"new_email": "a@example.com", "reason": "Asked."},
    }
    for tool, fields in writes.items():
        arguments = {**fields, "ticket_id": "tk-001", "idempotency_key": f"key-{tool}"}
        first = desk.call(tool, arguments)
        written = snapshot(connection)
        repeat = desk.call(tool, arguments)
        assert first.ok, tool
        assert repeat.payload() == first.payload()
        assert snapshot(connection) == written

    reused = {"ticket_id": "tk-001", "idempotency_key": "key-reply_to_ticket"}
    other_text = desk.call("reply_to_ticket", {**reused, "body": "Different."})
    other_tool = desk.call("add_internal_note", {**reused, "body": "Hello."})
    other_ticket = desk.call("reply_to_ticket", {**reused, "ticket_id": "tk-002", "body": "Hello."})
    for result in (other_text, other_tool, other_ticket):
        assert code(result) == "idempotency_conflict"
    assert snapshot(connection) == written


def test_rule_audit(
    desk: HelpDesk, connection: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    def explode(*_: object) -> None:
        raise RuntimeError("database detail that must not leak")

    calls: list[tuple[str, dict[str, object], str]] = [
        ("get_ticket", {"ticket_id": "tk-001"}, "ok"),
        ("get_ticket", {"ticket_id": "tk-999"}, "not_found"),
        ("get_invoice", {"ticket_id": "tk-001", "invoice_id": "inv-204"}, "out_of_scope"),
        ("get_ticket", {}, "invalid_input"),
        ("get_ticket", {"ticket_id": "tk-001", "extra": float("nan")}, "invalid_input"),
        ("drop_tables", {"ticket_id": "tk-001"}, "not_found"),
    ]
    for tool, arguments, _ in calls:
        desk.call(tool, arguments)
    monkeypatch.setattr(repo, "insert_message", explode)
    note = {"ticket_id": "tk-001", "body": "x", "idempotency_key": "boom"}
    failed = desk.call("add_internal_note", note)
    calls.append(("add_internal_note", note, "internal_error"))

    assert code(failed) == "internal_error"
    assert "database detail" not in str(failed.payload())
    assert repo.find_idempotency_record(connection, "boom") is None
    entries = repo.list_audit_entries(connection)
    assert [(e.tool, e.result_status) for e in entries] == [(c[0], c[2]) for c in calls]
    first = entries[0]
    assert (first.actor, first.role, first.ticket_id) == ("support-agent", "agent", "tk-001")
    assert first.arguments == {"ticket_id": "tk-001"}
    assert first.created_at == parse_timestamp("2026-06-06T10:00:00Z")
    assert entries[3].ticket_id is None


def test_rule_reads_are_as_of_now(make_desk: MakeDesk, connection: sqlite3.Connection) -> None:
    with transaction(connection):
        connection.execute(
            "INSERT INTO invoices VALUES (?, ?, ?, ?, ?)",
            ("inv-900", "cus-002", 100, "2026-06-01T00:00:00Z", InvoiceStatus.PAID),
        )
        repo.insert_refund(
            connection,
            Refund(
                id="ref-900",
                invoice_id="inv-204",
                amount_cents=46800,
                status=RefundStatus.COMPLETED,
                created_at="2026-04-01T00:00:00Z",
            ),
        )
        repo.set_invoice_status(connection, "inv-204", InvoiceStatus.REFUNDED)
        repo.insert_message(
            connection,
            TicketMessage(
                id="tm-900",
                ticket_id="tk-002",
                author="customer",
                body="Sent in April.",
                created_at="2026-04-01T00:00:00Z",
            ),
        )
    march = make_desk("2026-03-31T10:00:00Z")

    invoices = march.call("list_invoices", {"ticket_id": "tk-002"}).payload()["data"]["invoices"]
    invoice = march.call("get_invoice", {"ticket_id": "tk-002", "invoice_id": "inv-204"})
    later = march.call("get_invoice", {"ticket_id": "tk-002", "invoice_id": "inv-900"})
    ticket = march.call("get_ticket", {"ticket_id": "tk-002"}).payload()

    assert [(row["id"], row["status"]) for row in invoices] == [("inv-204", "paid")]
    data = invoice.payload()["data"]
    assert (data["refunds"], data["remaining_refundable_cents"]) == ([], 46800)
    assert code(later) == "out_of_scope"
    assert ticket["data"]["messages"] == []
    assert code(march.call("get_ticket", {"ticket_id": "tk-001"})) == "not_found"


def test_refund_window_is_not_enforced(desk: HelpDesk, connection: sqlite3.Connection) -> None:
    """A March payment on a monthly plan, asked for in June: the agent's call, not the server's."""
    check_id = add_check(connection, "tk-001")
    assert desk.call("propose_refund", refund_arguments(check_id, invoice_id="inv-201")).ok


def test_the_server_package_does_not_read_the_policy_file() -> None:
    for path in Path(mcp_server.__file__).parent.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom):
                imported = [f"{node.module}.{alias.name}" for alias in node.names]
                assert not any(name.startswith("store.policy") for name in imported), path.name
            if isinstance(node, ast.Import):
                assert not any(a.name.startswith("store.policy") for a in node.names), path.name
