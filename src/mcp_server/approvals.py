"""Deciding pending actions. Backend only: these are deliberately not MCP tools.

They live here rather than in `store`, which only keeps integrity: approving applies the server's
rules (the refund cap, as-of reads, audit) that sit above it.
"""

import logging
import sqlite3
from collections.abc import Callable
from datetime import datetime

from pydantic import JsonValue

from mcp_server import audit
from mcp_server.audit import OK_STATUS, Actor, AuditedCall
from mcp_server.clock import Clock
from mcp_server.errors import ErrorCode, ErrorDetail, Refused, ToolResult
from mcp_server.models import DecisionData
from mcp_server.views import REFUNDABLE_STATUSES, refunded_cents, status_after_refunds
from store import repo
from store.db import transaction
from store.models import (
    Decision,
    PendingAction,
    PendingActionStatus,
    PendingActionType,
    Refund,
    RefundStatus,
    Role,
)

logger = logging.getLogger(__name__)

APPROVE = "approve_action"
REJECT = "reject_action"
EXECUTE = "execute_action"


def approve_action(
    connection: sqlite3.Connection, action_id: str, decided_by: str, role: Role, clock: Clock
) -> ToolResult[DecisionData]:
    """Carry the action out, all or nothing. Audits the decision and the execution."""
    actor = Actor(decided_by, role)
    return _decide(connection, APPROVE, action_id, actor, clock.now(), _execute)


def reject_action(
    connection: sqlite3.Connection, action_id: str, decided_by: str, role: Role, clock: Clock
) -> ToolResult[DecisionData]:
    """Mark the action rejected. Nothing else changes."""
    actor = Actor(decided_by, role)
    return _decide(connection, REJECT, action_id, actor, clock.now(), _reject)


type _Effect = Callable[[sqlite3.Connection, PendingAction, Actor, datetime], DecisionData]


def _decide(
    connection: sqlite3.Connection,
    operation: str,
    action_id: str,
    actor: Actor,
    now: datetime,
    effect: _Effect,
) -> ToolResult[DecisionData]:
    arguments: dict[str, JsonValue] = {"action_id": action_id}
    with transaction(connection):
        action = _find(connection, action_id)
        ticket_id = None if action is None else action.ticket_id
        call = AuditedCall(actor, operation, arguments, ticket_id, now)
        try:
            with transaction(connection):
                pending = _require_decidable(action, actor)
                data = effect(connection, pending, actor, now)
        except Refused as refusal:
            audit.record(connection, call, refusal.code)
            return _failed(refusal.code, refusal.message)
        except Exception as error:  # noqa: BLE001 - every failure must be audited
            logger.error("%s raised", operation, exc_info=error)
            audit.record(connection, call, ErrorCode.INTERNAL_ERROR)
            return _failed(ErrorCode.INTERNAL_ERROR, "The decision failed. Nothing was changed.")
        audit.record(connection, call, OK_STATUS)
        if operation == APPROVE:
            executed = AuditedCall(actor, EXECUTE, arguments, ticket_id, now)
            audit.record(connection, executed, OK_STATUS)
    return ToolResult(ok=True, data=data)


def _failed(code: ErrorCode, message: str) -> ToolResult[DecisionData]:
    return ToolResult(ok=False, error=ErrorDetail(code=code, message=message))


def _find(connection: sqlite3.Connection, action_id: str) -> PendingAction | None:
    try:
        return repo.get_pending_action(connection, action_id)
    except repo.RecordNotFound:
        return None


def _require_decidable(action: PendingAction | None, actor: Actor) -> PendingAction:
    """The role is checked first, so others learn nothing about which actions exist."""
    if actor.role is not Role.SUPERVISOR:
        raise Refused(ErrorCode.FORBIDDEN, "Only a supervisor can decide a pending action.")
    if action is None:
        raise Refused(ErrorCode.NOT_FOUND, "No action with that id.")
    if action.status is not PendingActionStatus.PENDING:
        raise Refused(ErrorCode.ALREADY_DECIDED, f"That action is already {action.status}.")
    return action


def _mark(
    connection: sqlite3.Connection,
    action: PendingAction,
    status: PendingActionStatus,
    actor: Actor,
    now: datetime,
) -> None:
    decision = Decision(status=status, decided_by=actor.name, decided_at=now)
    repo.update_pending_action_status(connection, action.id, decision)


def _reject(
    connection: sqlite3.Connection, action: PendingAction, actor: Actor, now: datetime
) -> DecisionData:
    _mark(connection, action, PendingActionStatus.REJECTED, actor, now)
    return DecisionData(action_id=action.id, status=PendingActionStatus.REJECTED)


def _execute(
    connection: sqlite3.Connection, action: PendingAction, actor: Actor, now: datetime
) -> DecisionData:
    refund_id = None
    if action.type is PendingActionType.REFUND:
        refund_id = _execute_refund(connection, action, now)
    else:
        _execute_email_change(connection, action)
    _mark(connection, action, PendingActionStatus.EXECUTED, actor, now)
    return DecisionData(
        action_id=action.id, status=PendingActionStatus.EXECUTED, refund_id=refund_id
    )


def _execute_refund(connection: sqlite3.Connection, action: PendingAction, now: datetime) -> str:
    """The cap is checked again here, against every refund on record, whatever its date."""
    invoice_id = str(action.payload["invoice_id"])
    amount = action.payload["amount_cents"]
    if not isinstance(amount, int) or amount <= 0:
        raise ValueError(f"action {action.id} has no positive whole amount")
    record = repo.get_invoice_with_refunds(connection, invoice_id)
    if record.invoice.customer_id != repo.get_ticket(connection, action.ticket_id).customer_id:
        raise Refused(ErrorCode.OUT_OF_SCOPE, "The invoice is not the ticket customer's.")
    if record.invoice.status not in REFUNDABLE_STATUSES:
        raise Refused(ErrorCode.INVOICE_NOT_REFUNDABLE, "The invoice can no longer be refunded.")
    if amount > record.invoice.amount_cents - refunded_cents(record.refunds):
        raise Refused(
            ErrorCode.AMOUNT_EXCEEDS_REFUNDABLE,
            "The amount is now more than can be refunded. Reject the action instead.",
        )
    refund = Refund(
        id=repo.next_id(connection, repo.IdKind.REFUND),
        invoice_id=invoice_id,
        amount_cents=amount,
        status=RefundStatus.COMPLETED,
        created_at=now,
    )
    repo.insert_refund(connection, refund)
    status = status_after_refunds(record.invoice.amount_cents, [*record.refunds, refund])
    repo.set_invoice_status(connection, invoice_id, status)
    return refund.id


def _execute_email_change(connection: sqlite3.Connection, action: PendingAction) -> None:
    customer = repo.get_customer_for_ticket(connection, action.ticket_id)
    repo.update_customer_email(connection, customer.id, str(action.payload["new_email"]))
