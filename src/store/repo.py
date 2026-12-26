"""Typed queries over the database. Integrity only: the server's rules live above this layer."""

import sqlite3
from collections.abc import Mapping
from enum import Enum

from pydantic import BaseModel

from store.db import transaction
from store.models import (
    AuditEntry,
    Conversation,
    ConversationMessage,
    Customer,
    Decision,
    IdempotencyRecord,
    Invoice,
    InvoiceStatus,
    InvoiceWithRefunds,
    NewConversationMessage,
    PendingAction,
    PendingActionStatus,
    PolicyCheck,
    Refund,
    RefundStatus,
    Ticket,
    TicketMessage,
    TicketStatus,
    TicketWithMessages,
)
from store.rows import decode, encode, insert


class RecordNotFound(LookupError):
    """No row has the requested id."""


class IdKind(Enum):
    """Tables whose new rows need an id: the prefix, the width of its number, and the query."""

    REFUND = ("ref", 3, "SELECT id FROM refunds")
    TICKET_MESSAGE = ("tm", 3, "SELECT id FROM ticket_messages")
    PENDING_ACTION = ("a", 1, "SELECT id FROM pending_actions")
    POLICY_CHECK = ("pc", 3, "SELECT id FROM policy_checks")
    AUDIT_ENTRY = ("log", 3, "SELECT id FROM audit_log")

    def __init__(self, prefix: str, width: int, query: str) -> None:
        self.prefix = prefix
        self.width = width
        self.query = query


def next_id(connection: sqlite3.Connection, kind: IdKind) -> str:
    """The id after the highest one in use, so the same history always gives the same ids.

    Call it inside the transaction that inserts the row.
    """
    head = f"{kind.prefix}-"
    suffixes = (row["id"].removeprefix(head) for row in connection.execute(kind.query))
    highest = max((int(suffix) for suffix in suffixes if suffix.isdecimal()), default=0)
    return f"{head}{highest + 1:0{kind.width}d}"


def _fetch_one[RowModel: BaseModel](
    connection: sqlite3.Connection, model_type: type[RowModel], query: str, key: str
) -> RowModel:
    row = connection.execute(query, (key,)).fetchone()
    if row is None:
        raise RecordNotFound(f"no {model_type.__name__} for id {key!r}")
    return decode(model_type, row)


def _fetch_all[RowModel: BaseModel](
    connection: sqlite3.Connection,
    model_type: type[RowModel],
    query: str,
    parameters: Mapping[str, object] | None = None,
) -> list[RowModel]:
    return [decode(model_type, row) for row in connection.execute(query, parameters or {})]


def _update_one(connection: sqlite3.Connection, query: str, values: Mapping[str, object]) -> None:
    if connection.execute(query, values).rowcount == 0:
        raise RecordNotFound(f"no row to update for id {values['id']!r}")


# Customers


def get_customer(connection: sqlite3.Connection, customer_id: str) -> Customer:
    return _fetch_one(connection, Customer, "SELECT * FROM customers WHERE id = ?", customer_id)


def get_customer_for_ticket(connection: sqlite3.Connection, ticket_id: str) -> Customer:
    return get_customer(connection, get_ticket(connection, ticket_id).customer_id)


def list_customers(connection: sqlite3.Connection) -> list[Customer]:
    return _fetch_all(connection, Customer, "SELECT * FROM customers ORDER BY id")


def update_customer_email(connection: sqlite3.Connection, customer_id: str, email: str) -> Customer:
    with transaction(connection):
        current = get_customer(connection, customer_id)
        updated = Customer.model_validate({**current.model_dump(), "email": email})
        _update_one(
            connection, "UPDATE customers SET email = :email WHERE id = :id", encode(updated)
        )
    return updated


# Invoices and refunds


def get_invoice(connection: sqlite3.Connection, invoice_id: str) -> Invoice:
    return _fetch_one(connection, Invoice, "SELECT * FROM invoices WHERE id = ?", invoice_id)


def list_invoices(connection: sqlite3.Connection, customer_id: str) -> list[Invoice]:
    """Oldest payment first; open invoices, which have no payment date, come last."""
    query = """SELECT * FROM invoices WHERE customer_id = :customer_id
        ORDER BY paid_at IS NULL, paid_at, id"""
    return _fetch_all(connection, Invoice, query, {"customer_id": customer_id})


def set_invoice_status(
    connection: sqlite3.Connection, invoice_id: str, status: InvoiceStatus
) -> Invoice:
    _update_one(
        connection,
        "UPDATE invoices SET status = :status WHERE id = :id",
        {"id": invoice_id, "status": status.value},
    )
    return get_invoice(connection, invoice_id)


def insert_refund(connection: sqlite3.Connection, refund: Refund) -> None:
    insert(connection, refund)


def list_refunds(connection: sqlite3.Connection) -> list[Refund]:
    return _fetch_all(connection, Refund, "SELECT * FROM refunds ORDER BY created_at, rowid")


def get_invoice_with_refunds(connection: sqlite3.Connection, invoice_id: str) -> InvoiceWithRefunds:
    query = """SELECT * FROM refunds WHERE invoice_id = :invoice_id
        ORDER BY created_at, rowid"""
    return InvoiceWithRefunds(
        invoice=get_invoice(connection, invoice_id),
        refunds=_fetch_all(connection, Refund, query, {"invoice_id": invoice_id}),
    )


def get_refunded_total(connection: sqlite3.Connection, invoice_id: str) -> int:
    """Cents already refunded or on the way: every refund of the invoice that has not failed."""
    refunds = get_invoice_with_refunds(connection, invoice_id).refunds
    return sum(
        refund.amount_cents for refund in refunds if refund.status is not RefundStatus.FAILED
    )


# Tickets


def get_ticket(connection: sqlite3.Connection, ticket_id: str) -> Ticket:
    return _fetch_one(connection, Ticket, "SELECT * FROM tickets WHERE id = ?", ticket_id)


def get_ticket_with_messages(connection: sqlite3.Connection, ticket_id: str) -> TicketWithMessages:
    """Messages oldest first, internal notes included; equal times keep insertion order."""
    query = """SELECT * FROM ticket_messages WHERE ticket_id = :ticket_id
        ORDER BY created_at, rowid"""
    return TicketWithMessages(
        ticket=get_ticket(connection, ticket_id),
        messages=_fetch_all(connection, TicketMessage, query, {"ticket_id": ticket_id}),
    )


def insert_message(connection: sqlite3.Connection, message: TicketMessage) -> None:
    insert(connection, message)


def set_ticket_status(
    connection: sqlite3.Connection, ticket_id: str, status: TicketStatus
) -> Ticket:
    _update_one(
        connection,
        "UPDATE tickets SET status = :status WHERE id = :id",
        {"id": ticket_id, "status": status.value},
    )
    return get_ticket(connection, ticket_id)


# Policy checks


def insert_policy_check(connection: sqlite3.Connection, check: PolicyCheck) -> None:
    insert(connection, check)


def get_policy_check(connection: sqlite3.Connection, check_id: str) -> PolicyCheck:
    return _fetch_one(connection, PolicyCheck, "SELECT * FROM policy_checks WHERE id = ?", check_id)


# Pending actions


def insert_pending_action(connection: sqlite3.Connection, action: PendingAction) -> None:
    insert(connection, action)


def get_pending_action(connection: sqlite3.Connection, action_id: str) -> PendingAction:
    query = "SELECT * FROM pending_actions WHERE id = ?"
    return _fetch_one(connection, PendingAction, query, action_id)


def list_pending_actions(
    connection: sqlite3.Connection,
    ticket_id: str | None = None,
    status: PendingActionStatus | None = None,
) -> list[PendingAction]:
    """Actions of every status unless filtered, oldest first."""
    query = """SELECT * FROM pending_actions
        WHERE (:ticket_id IS NULL OR ticket_id = :ticket_id)
          AND (:status IS NULL OR status = :status)
        ORDER BY created_at, rowid"""
    parameters = {"ticket_id": ticket_id, "status": status.value if status else None}
    return _fetch_all(connection, PendingAction, query, parameters)


def update_pending_action_status(
    connection: sqlite3.Connection, action_id: str, decision: Decision
) -> PendingAction:
    query = """UPDATE pending_actions
        SET status = :status, decided_by = :decided_by, decided_at = :decided_at
        WHERE id = :id"""
    _update_one(connection, query, {**encode(decision), "id": action_id})
    return get_pending_action(connection, action_id)


# Audit log


def insert_audit_entry(connection: sqlite3.Connection, entry: AuditEntry) -> None:
    insert(connection, entry)


def list_audit_entries(
    connection: sqlite3.Connection, ticket_id: str | None = None
) -> list[AuditEntry]:
    """In the order they were written."""
    query = """SELECT * FROM audit_log
        WHERE :ticket_id IS NULL OR ticket_id = :ticket_id ORDER BY rowid"""
    return _fetch_all(connection, AuditEntry, query, {"ticket_id": ticket_id})


# Conversation history


def load_conversation(connection: sqlite3.Connection, ticket_id: str) -> list[ConversationMessage]:
    """The ticket's history in order; empty when the agent has not spoken on it yet."""
    query = """SELECT messages.* FROM messages
        JOIN conversations ON conversations.id = messages.conversation_id
        WHERE conversations.ticket_id = :ticket_id
        ORDER BY messages.position"""
    return _fetch_all(connection, ConversationMessage, query, {"ticket_id": ticket_id})


def append_conversation_message(
    connection: sqlite3.Connection, ticket_id: str, message: NewConversationMessage
) -> ConversationMessage:
    """Add to the end of the ticket's conversation, starting the conversation if needed."""
    with transaction(connection):
        history = load_conversation(connection, ticket_id)
        conversation_id = f"conv-{ticket_id}"
        if not history:
            _start_conversation(
                connection,
                Conversation(
                    id=conversation_id, ticket_id=ticket_id, created_at=message.created_at
                ),
            )
        position = len(history) + 1
        stored = ConversationMessage(
            **message.model_dump(),
            id=f"{conversation_id}-m{position}",
            conversation_id=conversation_id,
            position=position,
        )
        insert(connection, stored)
    return stored


def _start_conversation(connection: sqlite3.Connection, conversation: Conversation) -> None:
    exists = connection.execute(
        "SELECT 1 FROM conversations WHERE id = ?", (conversation.id,)
    ).fetchone()
    if exists is None:
        insert(connection, conversation)


# Idempotency


def find_idempotency_record(connection: sqlite3.Connection, key: str) -> IdempotencyRecord | None:
    """None when the key has not been used."""
    row = connection.execute("SELECT * FROM idempotency_keys WHERE key = ?", (key,)).fetchone()
    return None if row is None else decode(IdempotencyRecord, row)


def put_idempotency_record(connection: sqlite3.Connection, record: IdempotencyRecord) -> None:
    """Raises `sqlite3.IntegrityError` if the key is already used."""
    insert(connection, record)
