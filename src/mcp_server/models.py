"""Input and result models of the 13 tools."""

from datetime import date
from typing import Annotated

from pydantic import Field, StrictInt, StringConstraints

from schemas.check import Claim, ConflictDetail, Verdict
from schemas.common import ContractModel
from store.models import (
    EMAIL_PATTERN,
    Invoice,
    PendingAction,
    PendingActionStatus,
    PendingActionType,
    Refund,
    Ticket,
    TicketMessage,
    TicketStatus,
)


def _text(maximum: int) -> StringConstraints:
    return StringConstraints(strip_whitespace=True, min_length=1, max_length=maximum)


Identifier = Annotated[str, _text(100)]
ShortText = Annotated[str, _text(1000)]
LongText = Annotated[str, _text(4000)]


class TicketRequest(ContractModel):
    ticket_id: Identifier = Field(description="The ticket you are working on, e.g. tk-001.")


class SearchArticlesRequest(TicketRequest):
    query: ShortText = Field(description="What to look for, in plain words.")


class GetArticleRequest(TicketRequest):
    article_id: Identifier = Field(description="An article id from search_articles.")


class GetInvoiceRequest(TicketRequest):
    invoice_id: Identifier = Field(description="An invoice id from list_invoices.")


class CheckPolicyRequest(TicketRequest):
    question: ShortText = Field(
        description="One policy question, including the facts that change the answer, "
        "such as the customer's plan."
    )


class WriteRequest(TicketRequest):
    idempotency_key: Identifier = Field(
        description="A new unique string for each new action. Reuse it only to retry the "
        "very same call."
    )


class ReplyRequest(WriteRequest):
    body: LongText = Field(description="The message the customer will read.")


class EscalateTicketRequest(WriteRequest):
    reason: ShortText = Field(description="Why a person is needed, in one sentence.")
    note: LongText = Field(description="Internal note for the teammate; customers never see it.")


class AddInternalNoteRequest(WriteRequest):
    body: LongText = Field(description="Internal note; customers never see it.")


class ProposeRefundRequest(WriteRequest):
    invoice_id: Identifier = Field(description="The invoice to refund.")
    amount_cents: StrictInt = Field(gt=0, description="Amount in US cents: 3900 is $39.00.")
    policy_check_id: Identifier = Field(
        description="Id of a check_policy result on this ticket whose verdict is 'consistent'."
    )
    reason: ShortText = Field(description="Why the refund is due, for the person approving it.")


class ProposeBillingEmailChangeRequest(WriteRequest):
    new_email: Annotated[str, _text(254), StringConstraints(pattern=EMAIL_PATTERN)] = Field(
        description="The new billing email address."
    )
    reason: ShortText = Field(description="Why the change is wanted, for the person approving it.")


class PassageData(ContractModel):
    article_id: str
    title: str
    heading: str
    updated: date
    text: str


class PassageList(ContractModel):
    passages: list[PassageData]


class TicketData(ContractModel):
    ticket: Ticket
    messages: list[TicketMessage]


class InvoiceList(ContractModel):
    invoices: list[Invoice]


class InvoiceData(ContractModel):
    invoice: Invoice
    refunds: list[Refund]
    pending_refund_cents: int
    remaining_refundable_cents: int


class PolicyCheckData(ContractModel):
    policy_check_id: str
    verdict: Verdict
    claims: list[Claim]
    conflict: ConflictDetail | None = None


class PendingActionList(ContractModel):
    actions: list[PendingAction]


class MessageData(ContractModel):
    message_id: str
    ticket_status: TicketStatus


class ProposalData(ContractModel):
    action_id: str
    type: PendingActionType
    status: PendingActionStatus
    ticket_status: TicketStatus


class DecisionData(ContractModel):
    action_id: str
    status: PendingActionStatus
    refund_id: str | None = None
