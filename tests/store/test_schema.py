import sqlite3

import pytest

from schemas.check import Verdict
from schemas.common import Category
from store import repo
from store.db import transaction
from store.models import (
    ConversationRole,
    InvoiceStatus,
    MessageAuthor,
    PendingActionStatus,
    PendingActionType,
    Plan,
    RefundStatus,
    Role,
    TicketStatus,
)

TABLES = {
    "customers",
    "invoices",
    "refunds",
    "tickets",
    "ticket_messages",
    "pending_actions",
    "policy_checks",
    "conversations",
    "messages",
    "audit_log",
    "idempotency_keys",
}
AT = "2026-06-10T10:00:00Z"

# One valid row per table, inserted in this order on top of the base seed.
VALID_ROWS: dict[str, dict[str, object]] = {
    "customers": {"id": "x", "name": "n", "email": "e@example.com", "plan": "monthly",
                  "region": "US"},
    "invoices": {"id": "x", "customer_id": "cus-001", "amount_cents": 100, "paid_at": AT,
                 "status": "paid"},
    "refunds": {"id": "x", "invoice_id": "inv-201", "amount_cents": 1, "status": "completed",
                "created_at": AT},
    "tickets": {"id": "x", "customer_id": "cus-001", "text": "t", "category": "billing",
                "status": "open", "created_at": AT},
    "ticket_messages": {"id": "x", "ticket_id": "tk-001", "author": "agent", "body": "b",
                        "created_at": AT, "internal": 0},
    "pending_actions": {"id": "x", "ticket_id": "tk-001", "type": "refund", "payload": "{}",
                        "status": "pending", "idempotency_key": "k", "created_at": AT},
    "policy_checks": {"id": "x", "ticket_id": "tk-001", "question": "q",
                      "verdict": "consistent", "claims": "[]", "created_at": AT},
    "conversations": {"id": "x", "ticket_id": "tk-001", "created_at": AT},
    "messages": {"id": "x", "conversation_id": "x", "position": 1, "role": "user",
                 "content": "{}", "created_at": AT},
    "audit_log": {"id": "x", "actor": "a", "role": "agent", "tool": "t", "arguments": "{}",
                  "result_status": "ok", "created_at": AT},
}  # fmt: skip

ENUM_COLUMNS = [
    ("customers", "plan", Plan),
    ("invoices", "status", InvoiceStatus),
    ("refunds", "status", RefundStatus),
    ("tickets", "category", Category),
    ("tickets", "status", TicketStatus),
    ("ticket_messages", "author", MessageAuthor),
    ("pending_actions", "type", PendingActionType),
    ("pending_actions", "status", PendingActionStatus),
    ("policy_checks", "verdict", Verdict),
    ("messages", "role", ConversationRole),
    ("audit_log", "role", Role),
]


def insert_raw(connection: sqlite3.Connection, table: str, row: dict[str, object]) -> None:
    columns = ", ".join(row)
    marks = ", ".join(f":{column}" for column in row)
    connection.execute(f"INSERT INTO {table} ({columns}) VALUES ({marks})", row)


def test_schema_creates_every_table_as_strict(empty_database: sqlite3.Connection) -> None:
    rows = empty_database.execute("PRAGMA table_list").fetchall()
    strict = {row["name"] for row in rows if row["strict"]}
    assert strict == TABLES


def test_the_valid_rows_are_accepted(seeded: sqlite3.Connection) -> None:
    for table, row in VALID_ROWS.items():
        insert_raw(seeded, table, row)


@pytest.mark.parametrize(("table", "column", "enum"), ENUM_COLUMNS)
def test_enum_check_rejects_an_unknown_value(
    seeded: sqlite3.Connection, table: str, column: str, enum: type
) -> None:
    if table == "messages":
        insert_raw(seeded, "conversations", VALID_ROWS["conversations"])
    with pytest.raises(sqlite3.IntegrityError, match="CHECK"):
        insert_raw(seeded, table, {**VALID_ROWS[table], column: "nonsense"})


@pytest.mark.parametrize(("table", "column", "enum"), ENUM_COLUMNS)
def test_enum_check_lists_exactly_the_python_members(
    empty_database: sqlite3.Connection, table: str, column: str, enum: type
) -> None:
    query = "SELECT sql FROM sqlite_master WHERE name = ?"
    sql = empty_database.execute(query, (table,)).fetchone()["sql"]
    listed = sql.split(f"CHECK ({column} IN")[1].split("))")[0]
    assert sorted(listed.split("'")[1::2]) == sorted(member.value for member in enum)


@pytest.mark.parametrize(
    ("table", "column"),
    [
        ("invoices", "customer_id"),
        ("refunds", "invoice_id"),
        ("tickets", "customer_id"),
        ("ticket_messages", "ticket_id"),
        ("pending_actions", "ticket_id"),
        ("policy_checks", "ticket_id"),
        ("conversations", "ticket_id"),
        ("messages", "conversation_id"),
    ],
)
def test_foreign_keys_are_enforced(seeded: sqlite3.Connection, table: str, column: str) -> None:
    with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
        insert_raw(seeded, table, {**VALID_ROWS[table], column: "missing"})


def test_audit_log_accepts_an_unknown_ticket(seeded: sqlite3.Connection) -> None:
    insert_raw(seeded, "audit_log", {**VALID_ROWS["audit_log"], "ticket_id": "missing"})


@pytest.mark.parametrize("timestamp", ["2026-06-10 10:00:00", "2026-06-10T10:00:00+00:00"])
def test_timestamps_must_use_the_stored_form(seeded: sqlite3.Connection, timestamp: str) -> None:
    with pytest.raises(sqlite3.IntegrityError, match="CHECK"):
        insert_raw(seeded, "tickets", {**VALID_ROWS["tickets"], "created_at": timestamp})


def test_pending_action_idempotency_keys_are_unique(seeded: sqlite3.Connection) -> None:
    insert_raw(seeded, "pending_actions", VALID_ROWS["pending_actions"])
    with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
        insert_raw(seeded, "pending_actions", {**VALID_ROWS["pending_actions"], "id": "y"})


def test_transaction_rolls_back_on_error(seeded: sqlite3.Connection) -> None:
    with pytest.raises(RuntimeError), transaction(seeded):
        insert_raw(seeded, "customers", VALID_ROWS["customers"])
        raise RuntimeError
    with pytest.raises(repo.RecordNotFound):
        repo.get_customer(seeded, "x")
    assert not seeded.in_transaction


def test_nested_transaction_rolls_back_only_its_own_writes(seeded: sqlite3.Connection) -> None:
    with transaction(seeded):
        insert_raw(seeded, "customers", VALID_ROWS["customers"])
        with pytest.raises(RuntimeError), transaction(seeded):
            insert_raw(seeded, "customers", {**VALID_ROWS["customers"], "id": "y"})
            raise RuntimeError
    assert repo.get_customer(seeded, "x")
    with pytest.raises(repo.RecordNotFound):
        repo.get_customer(seeded, "y")
