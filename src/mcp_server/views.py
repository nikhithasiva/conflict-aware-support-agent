"""What can be seen: only this ticket's customer, and nothing dated after "now"."""

import sqlite3
from datetime import datetime

from mcp_server.errors import ErrorCode, Refused
from store import repo
from store.models import (
    InvoiceStatus,
    InvoiceWithRefunds,
    PendingAction,
    PendingActionStatus,
    PendingActionType,
    Refund,
    RefundStatus,
    Ticket,
)

REFUNDABLE_STATUSES = frozenset({InvoiceStatus.PAID, InvoiceStatus.PARTIALLY_REFUNDED})
_UNDECIDED = frozenset({PendingActionStatus.PENDING, PendingActionStatus.APPROVED})


def visible_ticket(connection: sqlite3.Connection, ticket_id: str, now: datetime) -> Ticket:
    try:
        ticket = repo.get_ticket(connection, ticket_id)
    except repo.RecordNotFound:
        ticket = None
    if ticket is None or ticket.created_at > now:
        raise Refused(ErrorCode.NOT_FOUND, "No ticket with that id.")
    return ticket


def visible_invoices(
    connection: sqlite3.Connection, customer_id: str, now: datetime
) -> list[InvoiceWithRefunds]:
    """The customer's invoices as they stood at `now`."""
    return [
        _as_of(repo.get_invoice_with_refunds(connection, invoice.id), now)
        for invoice in repo.list_invoices(connection, customer_id)
        if invoice.paid_at is None or invoice.paid_at <= now
    ]


def scoped_invoice(
    connection: sqlite3.Connection, ticket: Ticket, invoice_id: str, now: datetime
) -> InvoiceWithRefunds:
    """One refusal for every miss, so it cannot reveal whether another's invoice exists."""
    for record in visible_invoices(connection, ticket.customer_id, now):
        if record.invoice.id == invoice_id:
            return record
    raise Refused(ErrorCode.OUT_OF_SCOPE, "No invoice with that id on this ticket's account.")


def refunded_cents(refunds: list[Refund]) -> int:
    """Refunded or on the way: every refund that has not failed."""
    return sum(
        refund.amount_cents for refund in refunds if refund.status is not RefundStatus.FAILED
    )


def visible_actions(
    connection: sqlite3.Connection, now: datetime, ticket_id: str | None = None
) -> list[PendingAction]:
    """Actions still awaiting a decision or execution."""
    return [
        action
        for action in repo.list_pending_actions(connection, ticket_id)
        if action.status in _UNDECIDED and action.created_at <= now
    ]


def proposed_refund_cents(connection: sqlite3.Connection, invoice_id: str, now: datetime) -> int:
    """Cents asked for and not yet decided, on any ticket."""
    total = 0
    for action in visible_actions(connection, now):
        amount = action.payload.get("amount_cents")
        is_refund = action.type is PendingActionType.REFUND
        if is_refund and action.payload.get("invoice_id") == invoice_id and isinstance(amount, int):
            total += amount
    return total


def remaining_refundable_cents(record: InvoiceWithRefunds, proposed_cents: int) -> int:
    if record.invoice.status not in REFUNDABLE_STATUSES:
        return 0
    spent = refunded_cents(record.refunds) + proposed_cents
    return max(record.invoice.amount_cents - spent, 0)


def status_after_refunds(amount_cents: int, refunds: list[Refund]) -> InvoiceStatus:
    completed = sum(r.amount_cents for r in refunds if r.status is RefundStatus.COMPLETED)
    if completed >= amount_cents:
        return InvoiceStatus.REFUNDED
    return InvoiceStatus.PARTIALLY_REFUNDED if completed else InvoiceStatus.PAID


def _as_of(record: InvoiceWithRefunds, now: datetime) -> InvoiceWithRefunds:
    """Drop later refunds; if any were dropped, the stored status is from the future too."""
    refunds = [refund for refund in record.refunds if refund.created_at <= now]
    if len(refunds) == len(record.refunds):
        return record
    status = status_after_refunds(record.invoice.amount_cents, refunds)
    invoice = record.invoice.model_copy(update={"status": status})
    return InvoiceWithRefunds(invoice=invoice, refunds=refunds)
