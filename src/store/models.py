"""One pydantic model per table, and the enums their columns are restricted to."""

from enum import StrEnum
from typing import Self

from pydantic import Field, JsonValue, StrictBool, StrictInt, model_validator

from schemas.check import Claim, Verdict
from schemas.common import Category, ContractModel, NonEmptyStr
from store.clock import UtcTimestamp

EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class Plan(StrEnum):
    MONTHLY = "monthly"
    ANNUAL = "annual"


class InvoiceStatus(StrEnum):
    OPEN = "open"
    PAID = "paid"
    PARTIALLY_REFUNDED = "partially_refunded"
    REFUNDED = "refunded"


class RefundStatus(StrEnum):
    PENDING = "pending"
    COMPLETED = "completed"
    FAILED = "failed"


class TicketStatus(StrEnum):
    OPEN = "open"
    ANSWERED = "answered"
    ESCALATED = "escalated"
    PENDING_APPROVAL = "pending_approval"


class MessageAuthor(StrEnum):
    CUSTOMER = "customer"
    AGENT = "agent"
    SUPERVISOR = "supervisor"


class PendingActionType(StrEnum):
    REFUND = "refund"
    BILLING_EMAIL_CHANGE = "billing_email_change"


class PendingActionStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXECUTED = "executed"


class Role(StrEnum):
    """Who made an audited call."""

    AGENT = "agent"
    SUPERVISOR = "supervisor"
    CUSTOMER = "customer"
    SYSTEM = "system"


class ConversationRole(StrEnum):
    """Who produced a message in the agent's conversation history."""

    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"


class Customer(ContractModel):
    id: NonEmptyStr
    name: NonEmptyStr
    email: str = Field(pattern=EMAIL_PATTERN)
    plan: Plan
    region: NonEmptyStr


class Invoice(ContractModel):
    """`paid_at` is null exactly when the invoice is open."""

    id: NonEmptyStr
    customer_id: NonEmptyStr
    amount_cents: StrictInt = Field(gt=0)
    paid_at: UtcTimestamp | None = None
    status: InvoiceStatus

    @model_validator(mode="after")
    def _paid_at_matches_status(self) -> Self:
        if (self.status is InvoiceStatus.OPEN) != (self.paid_at is None):
            raise ValueError("paid_at must be null if and only if status is 'open'")
        return self


class Refund(ContractModel):
    id: NonEmptyStr
    invoice_id: NonEmptyStr
    amount_cents: StrictInt = Field(gt=0)
    status: RefundStatus
    created_at: UtcTimestamp


class Ticket(ContractModel):
    """`text` is the customer's opening message; later messages are `TicketMessage` rows."""

    id: NonEmptyStr
    customer_id: NonEmptyStr
    text: NonEmptyStr
    category: Category
    status: TicketStatus
    created_at: UtcTimestamp


class TicketMessage(ContractModel):
    """A message on a ticket. An `internal` one is a note the customer does not see."""

    id: NonEmptyStr
    ticket_id: NonEmptyStr
    author: MessageAuthor
    body: NonEmptyStr
    created_at: UtcTimestamp
    internal: StrictBool = False


class Decision(ContractModel):
    """A supervisor's ruling on a pending action, or the record that it was carried out."""

    status: PendingActionStatus
    decided_by: NonEmptyStr
    decided_at: UtcTimestamp

    @model_validator(mode="after")
    def _is_not_pending(self) -> Self:
        if self.status is PendingActionStatus.PENDING:
            raise ValueError("a decision cannot leave an action pending")
        return self


class PendingAction(ContractModel):
    id: NonEmptyStr
    ticket_id: NonEmptyStr
    type: PendingActionType
    payload: dict[str, JsonValue]
    status: PendingActionStatus
    idempotency_key: NonEmptyStr
    created_at: UtcTimestamp
    decided_by: NonEmptyStr | None = None
    decided_at: UtcTimestamp | None = None

    @model_validator(mode="after")
    def _decided_fields_match_status(self) -> Self:
        is_pending = self.status is PendingActionStatus.PENDING
        if (self.decided_by is None) != is_pending or (self.decided_at is None) != is_pending:
            raise ValueError("decided_by and decided_at are null if and only if status is pending")
        return self


class PolicyCheck(ContractModel):
    id: NonEmptyStr
    ticket_id: NonEmptyStr
    question: NonEmptyStr
    verdict: Verdict
    claims: list[Claim]
    created_at: UtcTimestamp


class Conversation(ContractModel):
    id: NonEmptyStr
    ticket_id: NonEmptyStr
    created_at: UtcTimestamp


class NewConversationMessage(ContractModel):
    """A message to append; the database layer gives it an id and a position."""

    role: ConversationRole
    content: JsonValue
    created_at: UtcTimestamp


class ConversationMessage(NewConversationMessage):
    id: NonEmptyStr
    conversation_id: NonEmptyStr
    position: StrictInt = Field(ge=1)


class AuditEntry(ContractModel):
    id: NonEmptyStr
    actor: NonEmptyStr
    role: Role
    tool: NonEmptyStr
    arguments: dict[str, JsonValue]
    result_status: NonEmptyStr
    created_at: UtcTimestamp
    ticket_id: NonEmptyStr | None = None


class IdempotencyRecord(ContractModel):
    """The stored result of a direct write, returned again when its key is repeated."""

    key: NonEmptyStr
    tool: NonEmptyStr
    ticket_id: NonEmptyStr
    result: JsonValue


class TicketWithMessages(ContractModel):
    ticket: Ticket
    messages: list[TicketMessage]


class InvoiceWithRefunds(ContractModel):
    invoice: Invoice
    refunds: list[Refund]
