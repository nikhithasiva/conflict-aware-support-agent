import sqlite3
from collections.abc import Callable

import pytest
from pydantic import ValidationError

from schemas.check import Claim, Verdict
from store import repo
from store.clock import Clock
from store.models import (
    AuditEntry,
    ConversationRole,
    Decision,
    IdempotencyRecord,
    InvoiceStatus,
    MessageAuthor,
    NewConversationMessage,
    PendingAction,
    PendingActionStatus,
    PendingActionType,
    PolicyCheck,
    Refund,
    RefundStatus,
    Role,
    TicketMessage,
    TicketStatus,
)

NOW = Clock.fixed("2026-06-10T10:00:00Z").now()


def make_action(action_id: str = "a-12", key: str = "key-1") -> PendingAction:
    return PendingAction(
        id=action_id,
        ticket_id="tk-002",
        type=PendingActionType.REFUND,
        payload={"invoice_id": "inv-204", "amount_cents": 46800},
        status=PendingActionStatus.PENDING,
        idempotency_key=key,
        created_at=NOW,
    )


def test_ticket_and_its_customer(seeded: sqlite3.Connection) -> None:
    found = repo.get_ticket_with_messages(seeded, "tk-003")
    assert found.ticket == repo.get_ticket(seeded, "tk-003")
    assert [message.id for message in found.messages] == ["tm-002", "tm-003"]
    assert repo.get_customer_for_ticket(seeded, "tk-003").id == "cus-006"
    assert len(repo.list_customers(seeded)) == 25


def test_messages_at_the_same_instant_keep_insertion_order(seeded: sqlite3.Connection) -> None:
    for message_id in ("tm-900", "tm-100"):
        repo.insert_message(
            seeded,
            TicketMessage(
                id=message_id,
                ticket_id="tk-001",
                author=MessageAuthor.AGENT,
                body="note",
                created_at=NOW,
                internal=True,
            ),
        )
    messages = repo.get_ticket_with_messages(seeded, "tk-001").messages
    assert [message.id for message in messages][-2:] == ["tm-900", "tm-100"]
    assert messages[-1].internal is True


def test_status_and_email_updates(seeded: sqlite3.Connection) -> None:
    ticket = repo.set_ticket_status(seeded, "tk-001", TicketStatus.PENDING_APPROVAL)
    assert ticket.status is TicketStatus.PENDING_APPROVAL
    repo.update_customer_email(seeded, "cus-001", "new@example.com")
    assert repo.get_customer(seeded, "cus-001").email == "new@example.com"
    with pytest.raises(ValidationError):
        repo.update_customer_email(seeded, "cus-001", "not an address")


def test_invoices_and_refunds(seeded: sqlite3.Connection) -> None:
    invoices = repo.list_invoices(seeded, "cus-004")
    assert [invoice.status for invoice in invoices][-1] is InvoiceStatus.OPEN
    assert all(invoice.customer_id == "cus-004" for invoice in invoices)
    assert repo.get_refunded_total(seeded, "inv-204") == 0
    refund = Refund(
        id=repo.next_id(seeded, repo.IdKind.REFUND),
        invoice_id="inv-204",
        amount_cents=800,
        status=RefundStatus.COMPLETED,
        created_at=NOW,
    )
    repo.insert_refund(seeded, refund)
    repo.set_invoice_status(seeded, "inv-204", InvoiceStatus.PARTIALLY_REFUNDED)
    found = repo.get_invoice_with_refunds(seeded, "inv-204")
    assert found.refunds == [refund]
    assert found.invoice.status is InvoiceStatus.PARTIALLY_REFUNDED
    assert repo.get_refunded_total(seeded, "inv-204") == 800
    assert refund in repo.list_refunds(seeded)


def test_failed_refunds_do_not_count(seeded: sqlite3.Connection) -> None:
    failed = next(r for r in repo.list_refunds(seeded) if r.status is RefundStatus.FAILED)
    assert repo.get_refunded_total(seeded, failed.invoice_id) == 0


def test_policy_check_round_trip(seeded: sqlite3.Connection) -> None:
    check = PolicyCheck(
        id="pc-001",
        ticket_id="tk-002",
        question="Can this be refunded?",
        verdict=Verdict.CONSISTENT,
        claims=[Claim(article_id="billing-faq", quote="up to 14 days", claim="14 days")],
        created_at=NOW,
    )
    repo.insert_policy_check(seeded, check)
    assert repo.get_policy_check(seeded, "pc-001") == check


def test_pending_action_round_trip_and_decision(seeded: sqlite3.Connection) -> None:
    action = make_action()
    repo.insert_pending_action(seeded, action)
    assert repo.get_pending_action(seeded, "a-12") == action
    assert repo.list_pending_actions(seeded, ticket_id="tk-002") == [action]
    assert repo.list_pending_actions(seeded, ticket_id="tk-001") == []
    decision = Decision(status=PendingActionStatus.APPROVED, decided_by="sam", decided_at=NOW)
    updated = repo.update_pending_action_status(seeded, "a-12", decision)
    assert (updated.status, updated.decided_by, updated.decided_at) == (
        PendingActionStatus.APPROVED,
        "sam",
        NOW,
    )
    assert repo.list_pending_actions(seeded, status=PendingActionStatus.PENDING) == []
    assert repo.list_pending_actions(seeded) == [updated]
    assert repo.next_id(seeded, repo.IdKind.PENDING_ACTION) == "a-13"


def test_pending_action_key_cannot_be_reused(seeded: sqlite3.Connection) -> None:
    repo.insert_pending_action(seeded, make_action())
    with pytest.raises(sqlite3.IntegrityError):
        repo.insert_pending_action(seeded, make_action(action_id="a-13"))


def test_audit_round_trip(seeded: sqlite3.Connection) -> None:
    entry = AuditEntry(
        id=repo.next_id(seeded, repo.IdKind.AUDIT_ENTRY),
        actor="agent",
        role=Role.AGENT,
        tool="get_invoice",
        arguments={"ticket_id": "nope", "nested": {"b": 1, "a": None}},
        result_status="refused",
        created_at=NOW,
        ticket_id="nope",
    )
    repo.insert_audit_entry(seeded, entry)
    assert repo.list_audit_entries(seeded) == [entry]
    assert repo.list_audit_entries(seeded, "nope") == [entry]
    assert repo.list_audit_entries(seeded, "tk-001") == []


def test_conversation_appends_in_order(seeded: sqlite3.Connection) -> None:
    assert repo.load_conversation(seeded, "tk-001") == []
    turns = [
        NewConversationMessage(role=ConversationRole.USER, content="hello", created_at=NOW),
        NewConversationMessage(
            role=ConversationRole.ASSISTANT, content=[{"type": "text"}], created_at=NOW
        ),
    ]
    stored = [repo.append_conversation_message(seeded, "tk-001", turn) for turn in turns]
    assert repo.load_conversation(seeded, "tk-001") == stored
    assert [message.position for message in stored] == [1, 2]


def test_idempotency_round_trip(seeded: sqlite3.Connection) -> None:
    assert repo.find_idempotency_record(seeded, "k") is None
    record = IdempotencyRecord(
        key="k", tool="reply_to_ticket", ticket_id="tk-001", result={"message_id": "tm-011"}
    )
    repo.put_idempotency_record(seeded, record)
    assert repo.find_idempotency_record(seeded, "k") == record
    with pytest.raises(sqlite3.IntegrityError):
        repo.put_idempotency_record(seeded, record)


@pytest.mark.parametrize(
    "lookup",
    [
        repo.get_ticket,
        repo.get_customer,
        repo.get_invoice,
        repo.get_refunded_total,
        repo.get_policy_check,
        repo.get_pending_action,
        repo.get_ticket_with_messages,
    ],
)
def test_missing_records_raise(
    seeded: sqlite3.Connection, lookup: Callable[[sqlite3.Connection, str], object]
) -> None:
    with pytest.raises(repo.RecordNotFound):
        lookup(seeded, "missing")


def test_updating_a_missing_record_raises(seeded: sqlite3.Connection) -> None:
    with pytest.raises(repo.RecordNotFound):
        repo.set_ticket_status(seeded, "missing", TicketStatus.OPEN)
