"""Reads for the page. They are not tool calls, so they write no audit row."""

import sqlite3

from api.errors import ApiFailure
from api.models import ApprovalItem, TicketDetail, TicketSummary
from store import repo
from store.models import AuditEntry, PendingAction, PendingActionStatus, PolicyCheck, Ticket
from store.rows import decode


def require_ticket(connection: sqlite3.Connection, ticket_id: str) -> Ticket:
    try:
        return repo.get_ticket(connection, ticket_id)
    except repo.RecordNotFound as error:
        raise ApiFailure(404, "not_found", "No ticket with that id.") from error


def _summary(connection: sqlite3.Connection, ticket: Ticket) -> TicketSummary:
    customer = repo.get_customer(connection, ticket.customer_id)
    return TicketSummary(**ticket.model_dump(), customer_name=customer.name)


def ticket_summaries(connection: sqlite3.Connection) -> list[TicketSummary]:
    rows = connection.execute("SELECT * FROM tickets ORDER BY id")
    return [_summary(connection, decode(Ticket, row)) for row in rows]


def _policy_checks(connection: sqlite3.Connection, ticket_id: str) -> list[PolicyCheck]:
    query = "SELECT * FROM policy_checks WHERE ticket_id = ? ORDER BY created_at, rowid"
    return [decode(PolicyCheck, row) for row in connection.execute(query, (ticket_id,))]


def ticket_detail(connection: sqlite3.Connection, ticket_id: str) -> TicketDetail:
    ticket = require_ticket(connection, ticket_id)
    messages = repo.get_ticket_with_messages(connection, ticket_id).messages
    return TicketDetail(
        ticket=_summary(connection, ticket),
        messages=[message for message in messages if not message.internal],
        internal_notes=[message for message in messages if message.internal],
        pending_actions=repo.list_pending_actions(connection, ticket_id),
        policy_checks=_policy_checks(connection, ticket_id),
    )


def _relied_on(connection: sqlite3.Connection, action: PendingAction) -> PolicyCheck | None:
    """A refund names the policy check it relied on; an email change needs none."""
    check_id = action.payload.get("policy_check_id")
    if not isinstance(check_id, str):
        return None
    return repo.get_policy_check(connection, check_id)


def approval_queue(connection: sqlite3.Connection) -> list[ApprovalItem]:
    pending = repo.list_pending_actions(connection, status=PendingActionStatus.PENDING)
    return [
        ApprovalItem(
            action=action,
            ticket=_summary(connection, repo.get_ticket(connection, action.ticket_id)),
            customer=repo.get_customer_for_ticket(connection, action.ticket_id),
            policy_check=_relied_on(connection, action),
        )
        for action in pending
    ]


def audit_trail(connection: sqlite3.Connection, ticket_id: str) -> list[AuditEntry]:
    require_ticket(connection, ticket_id)
    return repo.list_audit_entries(connection, ticket_id)
