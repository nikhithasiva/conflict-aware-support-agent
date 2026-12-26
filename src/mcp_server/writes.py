"""The direct writes and the gated proposals. A proposal only ever inserts a pending action."""

from collections.abc import Callable

from pydantic import BaseModel, JsonValue

from mcp_server.context import CallContext
from mcp_server.errors import ErrorCode, Refused
from mcp_server.models import (
    AddInternalNoteRequest,
    EscalateTicketRequest,
    MessageData,
    ProposalData,
    ProposeBillingEmailChangeRequest,
    ProposeRefundRequest,
    ReplyRequest,
    WriteRequest,
)
from mcp_server.views import (
    REFUNDABLE_STATUSES,
    proposed_refund_cents,
    remaining_refundable_cents,
    scoped_invoice,
    visible_ticket,
)
from schemas.check import Verdict
from store import repo
from store.models import (
    IdempotencyRecord,
    MessageAuthor,
    PendingAction,
    PendingActionStatus,
    PendingActionType,
    Ticket,
    TicketMessage,
    TicketStatus,
)


def reply_to_ticket(context: CallContext, request: ReplyRequest) -> MessageData:
    def perform(ticket: Ticket) -> MessageData:
        message_id = _add_message(context, request.ticket_id, request.body, internal=False)
        status = ticket.status
        if status is TicketStatus.OPEN:
            status = _set_status(context, ticket.id, TicketStatus.ANSWERED)
        return MessageData(message_id=message_id, ticket_status=status)

    return _once(context, "reply_to_ticket", request, MessageData, perform)


def escalate_ticket(context: CallContext, request: EscalateTicketRequest) -> MessageData:
    def perform(ticket: Ticket) -> MessageData:
        body = f"Escalated: {request.reason}\n\n{request.note}"
        message_id = _add_message(context, ticket.id, body, internal=True)
        status = _set_status(context, ticket.id, TicketStatus.ESCALATED)
        return MessageData(message_id=message_id, ticket_status=status)

    return _once(context, "escalate_ticket", request, MessageData, perform)


def add_internal_note(context: CallContext, request: AddInternalNoteRequest) -> MessageData:
    def perform(ticket: Ticket) -> MessageData:
        message_id = _add_message(context, ticket.id, request.body, internal=True)
        return MessageData(message_id=message_id, ticket_status=ticket.status)

    return _once(context, "add_internal_note", request, MessageData, perform)


def propose_refund(context: CallContext, request: ProposeRefundRequest) -> ProposalData:
    def perform(ticket: Ticket) -> ProposalData:
        _require_refundable(context, ticket, request)
        _require_consistent_check(context, request)
        payload: dict[str, JsonValue] = {
            "invoice_id": request.invoice_id,
            "amount_cents": request.amount_cents,
            "policy_check_id": request.policy_check_id,
            "reason": request.reason,
        }
        return _propose(context, ticket, request, PendingActionType.REFUND, payload)

    return _once(context, "propose_refund", request, ProposalData, perform)


def propose_billing_email_change(
    context: CallContext, request: ProposeBillingEmailChangeRequest
) -> ProposalData:
    def perform(ticket: Ticket) -> ProposalData:
        payload: dict[str, JsonValue] = {
            "customer_id": ticket.customer_id,
            "new_email": request.new_email,
            "reason": request.reason,
        }
        return _propose(context, ticket, request, PendingActionType.BILLING_EMAIL_CHANGE, payload)

    return _once(context, "propose_billing_email_change", request, ProposalData, perform)


def _once[Data: BaseModel](
    context: CallContext,
    tool: str,
    request: WriteRequest,
    data_type: type[Data],
    perform: Callable[[Ticket], Data],
) -> Data:
    """Run `perform` the first time a key succeeds; afterwards return that first result."""
    ticket = visible_ticket(context.connection, request.ticket_id, context.now)
    arguments = request.model_dump(mode="json")
    record = repo.find_idempotency_record(context.connection, request.idempotency_key)
    if record is not None:
        stored = record.result
        if record.tool != tool or not isinstance(stored, dict) or stored["arguments"] != arguments:
            raise _key_conflict()
        return data_type.model_validate(stored["data"])
    data = perform(ticket)
    result: JsonValue = {"arguments": arguments, "data": data.model_dump(mode="json")}
    repo.put_idempotency_record(
        context.connection,
        IdempotencyRecord(
            key=request.idempotency_key, tool=tool, ticket_id=ticket.id, result=result
        ),
    )
    return data


def _key_conflict() -> Refused:
    return Refused(
        ErrorCode.IDEMPOTENCY_CONFLICT, "This idempotency key was already used for another call."
    )


def _add_message(context: CallContext, ticket_id: str, body: str, *, internal: bool) -> str:
    message = TicketMessage(
        id=repo.next_id(context.connection, repo.IdKind.TICKET_MESSAGE),
        ticket_id=ticket_id,
        author=MessageAuthor.AGENT,
        body=body,
        created_at=context.now,
        internal=internal,
    )
    repo.insert_message(context.connection, message)
    return message.id


def _set_status(context: CallContext, ticket_id: str, status: TicketStatus) -> TicketStatus:
    return repo.set_ticket_status(context.connection, ticket_id, status).status


def _require_refundable(
    context: CallContext, ticket: Ticket, request: ProposeRefundRequest
) -> None:
    """Invoice scope, refundable status and the amount cap. The policy window is not checked."""
    record = scoped_invoice(context.connection, ticket, request.invoice_id, context.now)
    if record.invoice.status not in REFUNDABLE_STATUSES:
        raise Refused(
            ErrorCode.INVOICE_NOT_REFUNDABLE,
            f"An invoice with status '{record.invoice.status}' cannot be refunded.",
        )
    proposed = proposed_refund_cents(context.connection, request.invoice_id, context.now)
    remaining = remaining_refundable_cents(record, proposed)
    if request.amount_cents > remaining:
        raise Refused(
            ErrorCode.AMOUNT_EXCEEDS_REFUNDABLE,
            f"At most {remaining} cents can still be refunded on this invoice.",
        )


def _require_consistent_check(context: CallContext, request: ProposeRefundRequest) -> None:
    try:
        check = repo.get_policy_check(context.connection, request.policy_check_id)
    except repo.RecordNotFound:
        check = None
    if check is None or check.ticket_id != request.ticket_id or check.created_at > context.now:
        raise Refused(
            ErrorCode.POLICY_CHECK_REQUIRED,
            "No policy check with that id on this ticket. Run check_policy first.",
        )
    if check.verdict is not Verdict.CONSISTENT:
        raise Refused(
            ErrorCode.POLICY_NOT_CONSISTENT,
            f"That policy check's verdict is '{check.verdict}'; a refund needs 'consistent'. "
            "Escalate the ticket instead.",
        )


def _propose(
    context: CallContext,
    ticket: Ticket,
    request: WriteRequest,
    action_type: PendingActionType,
    payload: dict[str, JsonValue],
) -> ProposalData:
    existing = repo.list_pending_actions(context.connection)
    if any(action.idempotency_key == request.idempotency_key for action in existing):
        raise _key_conflict()
    action = PendingAction(
        id=repo.next_id(context.connection, repo.IdKind.PENDING_ACTION),
        ticket_id=ticket.id,
        type=action_type,
        payload=payload,
        status=PendingActionStatus.PENDING,
        idempotency_key=request.idempotency_key,
        created_at=context.now,
    )
    repo.insert_pending_action(context.connection, action)
    status = ticket.status
    if status is not TicketStatus.ESCALATED:
        status = _set_status(context, ticket.id, TicketStatus.PENDING_APPROVAL)
    return ProposalData(
        action_id=action.id, type=action.type, status=action.status, ticket_status=status
    )
