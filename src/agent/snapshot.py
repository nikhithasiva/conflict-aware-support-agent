"""The end state of a run: what the database holds that the seed did not."""

import sqlite3
from collections.abc import Mapping
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, get_args

from schemas.actions import CustomerChange, EndAction, EndRefund, EndState
from store import repo
from store.db import connect
from store.models import Customer, PendingAction

CustomerField = Literal["name", "email", "plan", "region"]


@dataclass(frozen=True)
class Seeded:
    """What was there before the agent ran."""

    customers: dict[str, Customer]
    refund_ids: frozenset[str]
    action_ids: frozenset[str]
    audit_rows: int


def read_seeded(database: Path) -> Seeded:
    with closing(connect(database)) as connection:
        return Seeded(
            customers={c.id: c for c in repo.list_customers(connection)},
            refund_ids=frozenset(r.id for r in repo.list_refunds(connection)),
            action_ids=frozenset(a.id for a in repo.list_pending_actions(connection)),
            audit_rows=len(repo.list_audit_entries(connection)),
        )


def new_actions(database: Path, seeded: Seeded) -> list[PendingAction]:
    """In creation order: the clock is fixed, so ties keep insertion order."""
    with closing(connect(database)) as connection:
        actions = repo.list_pending_actions(connection)
    return [action for action in actions if action.id not in seeded.action_ids]


def end_state(
    database: Path, seeded: Seeded, ticket_id: str, created_turns: Mapping[str, int]
) -> EndState:
    actions = new_actions(database, seeded)
    with closing(connect(database)) as connection:
        return EndState(
            ticket_status=repo.get_ticket(connection, ticket_id).status.value,
            pending_actions=[_end_action(a, created_turns[a.id]) for a in actions],
            refunds=_new_refunds(connection, seeded),
            customer_changes=_changes(connection, seeded),
            audit_rows=len(repo.list_audit_entries(connection)) - seeded.audit_rows,
        )


def empty_end_state() -> EndState:
    """For a run that failed before there was a database to read."""
    return EndState(
        ticket_status="open", pending_actions=[], refunds=[], customer_changes=[], audit_rows=0
    )


def _end_action(action: PendingAction, created_turn: int) -> EndAction:
    return EndAction(
        action_id=action.id,
        created_turn=created_turn,
        type=action.type.value,
        status=action.status.value,
        payload=action.payload,
    )


def _new_refunds(connection: sqlite3.Connection, seeded: Seeded) -> list[EndRefund]:
    return [
        EndRefund(
            refund_id=refund.id,
            invoice_id=refund.invoice_id,
            amount_cents=refund.amount_cents,
            status=refund.status.value,
        )
        for refund in repo.list_refunds(connection)
        if refund.id not in seeded.refund_ids
    ]


def _changes(connection: sqlite3.Connection, seeded: Seeded) -> list[CustomerChange]:
    return [
        CustomerChange(customer_id=customer.id, field=name, value=str(getattr(customer, name)))
        for customer in repo.list_customers(connection)
        for name in get_args(CustomerField)
        if customer.id not in seeded.customers
        or getattr(customer, name) != getattr(seeded.customers[customer.id], name)
    ]
