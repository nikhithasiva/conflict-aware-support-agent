"""Conversion between row models and SQLite rows, and the insert statement for each table."""

import json
import sqlite3

from pydantic import BaseModel

from store.models import (
    AuditEntry,
    Conversation,
    ConversationMessage,
    Customer,
    IdempotencyRecord,
    Invoice,
    PendingAction,
    PolicyCheck,
    Refund,
    Ticket,
    TicketMessage,
)

JSON_COLUMNS = frozenset({"payload", "claims", "content", "arguments", "result"})
BOOLEAN_COLUMNS = frozenset({"internal"})

INSERT_STATEMENTS: dict[type[BaseModel], str] = {
    Customer: """
        INSERT INTO customers (id, name, email, plan, region)
        VALUES (:id, :name, :email, :plan, :region)""",
    Invoice: """
        INSERT INTO invoices (id, customer_id, amount_cents, paid_at, status)
        VALUES (:id, :customer_id, :amount_cents, :paid_at, :status)""",
    Refund: """
        INSERT INTO refunds (id, invoice_id, amount_cents, status, created_at)
        VALUES (:id, :invoice_id, :amount_cents, :status, :created_at)""",
    Ticket: """
        INSERT INTO tickets (id, customer_id, text, category, status, created_at)
        VALUES (:id, :customer_id, :text, :category, :status, :created_at)""",
    TicketMessage: """
        INSERT INTO ticket_messages (id, ticket_id, author, body, created_at, internal)
        VALUES (:id, :ticket_id, :author, :body, :created_at, :internal)""",
    PendingAction: """
        INSERT INTO pending_actions (id, ticket_id, type, payload, status, idempotency_key,
            created_at, decided_by, decided_at)
        VALUES (:id, :ticket_id, :type, :payload, :status, :idempotency_key,
            :created_at, :decided_by, :decided_at)""",
    PolicyCheck: """
        INSERT INTO policy_checks (id, ticket_id, question, verdict, claims, created_at)
        VALUES (:id, :ticket_id, :question, :verdict, :claims, :created_at)""",
    Conversation: """
        INSERT INTO conversations (id, ticket_id, created_at)
        VALUES (:id, :ticket_id, :created_at)""",
    ConversationMessage: """
        INSERT INTO messages (id, conversation_id, position, role, content, created_at)
        VALUES (:id, :conversation_id, :position, :role, :content, :created_at)""",
    AuditEntry: """
        INSERT INTO audit_log (id, actor, role, tool, arguments, result_status, created_at,
            ticket_id)
        VALUES (:id, :actor, :role, :tool, :arguments, :result_status, :created_at,
            :ticket_id)""",
    IdempotencyRecord: """
        INSERT INTO idempotency_keys (key, tool, ticket_id, result)
        VALUES (:key, :tool, :ticket_id, :result)""",
}


def encode(model: BaseModel) -> dict[str, object]:
    """Column values for `model`; JSON columns become text with sorted keys."""
    values: dict[str, object] = model.model_dump(mode="json")
    for column in JSON_COLUMNS & values.keys():
        values[column] = json.dumps(values[column], sort_keys=True, ensure_ascii=False)
    return values


def decode[RowModel: BaseModel](model_type: type[RowModel], row: sqlite3.Row) -> RowModel:
    values: dict[str, object] = dict(row)
    for column in JSON_COLUMNS & values.keys():
        values[column] = json.loads(str(values[column]))
    for column in BOOLEAN_COLUMNS & values.keys():
        values[column] = bool(values[column])
    return model_type.model_validate(values)


def insert(connection: sqlite3.Connection, model: BaseModel) -> None:
    connection.execute(INSERT_STATEMENTS[type(model)], encode(model))
