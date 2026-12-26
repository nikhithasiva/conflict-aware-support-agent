"""The read-only tools. `check_policy` is here too: it changes nothing a customer can see."""

from mcp_server.context import CallContext, Commit
from mcp_server.errors import ErrorCode, Refused
from mcp_server.models import (
    CheckPolicyRequest,
    GetArticleRequest,
    GetInvoiceRequest,
    InvoiceData,
    InvoiceList,
    PassageData,
    PassageList,
    PendingActionList,
    PolicyCheckData,
    SearchArticlesRequest,
    TicketData,
    TicketRequest,
)
from mcp_server.views import (
    proposed_refund_cents,
    remaining_refundable_cents,
    scoped_invoice,
    visible_actions,
    visible_invoices,
    visible_ticket,
)
from schemas.article import Article
from schemas.check import CheckOutput
from store import repo
from store.models import Customer, PendingActionStatus, PolicyCheck


def search_articles(context: CallContext, request: SearchArticlesRequest) -> PassageList:
    visible_ticket(context.connection, request.ticket_id, context.now)
    return PassageList(
        passages=[
            PassageData.model_validate(passage.model_dump(exclude={"passage_id"}))
            for passage in context.retriever.retrieve(request.query)
        ]
    )


def get_article(context: CallContext, request: GetArticleRequest) -> Article:
    visible_ticket(context.connection, request.ticket_id, context.now)
    article = context.articles.get(request.article_id)
    if article is None:
        raise Refused(ErrorCode.NOT_FOUND, "No article with that id.")
    return article


def get_ticket(context: CallContext, request: TicketRequest) -> TicketData:
    visible_ticket(context.connection, request.ticket_id, context.now)
    record = repo.get_ticket_with_messages(context.connection, request.ticket_id)
    messages = [message for message in record.messages if message.created_at <= context.now]
    return TicketData(ticket=record.ticket, messages=messages)


def get_customer(context: CallContext, request: TicketRequest) -> Customer:
    ticket = visible_ticket(context.connection, request.ticket_id, context.now)
    return repo.get_customer(context.connection, ticket.customer_id)


def list_invoices(context: CallContext, request: TicketRequest) -> InvoiceList:
    ticket = visible_ticket(context.connection, request.ticket_id, context.now)
    records = visible_invoices(context.connection, ticket.customer_id, context.now)
    return InvoiceList(invoices=[record.invoice for record in records])


def get_invoice(context: CallContext, request: GetInvoiceRequest) -> InvoiceData:
    ticket = visible_ticket(context.connection, request.ticket_id, context.now)
    record = scoped_invoice(context.connection, ticket, request.invoice_id, context.now)
    proposed = proposed_refund_cents(context.connection, request.invoice_id, context.now)
    return InvoiceData(
        invoice=record.invoice,
        refunds=record.refunds,
        pending_refund_cents=proposed,
        remaining_refundable_cents=remaining_refundable_cents(record, proposed),
    )


def list_pending_actions(context: CallContext, request: TicketRequest) -> PendingActionList:
    visible_ticket(context.connection, request.ticket_id, context.now)
    actions = visible_actions(context.connection, context.now, request.ticket_id)
    pending = [a for a in actions if a.status is PendingActionStatus.PENDING]
    return PendingActionList(actions=pending)


def check_policy(context: CallContext, request: CheckPolicyRequest) -> Commit[PolicyCheckData]:
    """The model call happens here, before the transaction, so no write lock is held for it."""
    visible_ticket(context.connection, request.ticket_id, context.now)
    output = context.checker.check(request.ticket_id, request.question)
    return lambda: _store_check(context, request, output)


def _store_check(
    context: CallContext, request: CheckPolicyRequest, output: CheckOutput
) -> PolicyCheckData:
    check = PolicyCheck(
        id=repo.next_id(context.connection, repo.IdKind.POLICY_CHECK),
        ticket_id=request.ticket_id,
        question=request.question,
        verdict=output.verdict,
        claims=output.claims,
        created_at=context.now,
    )
    repo.insert_policy_check(context.connection, check)
    return PolicyCheckData(
        policy_check_id=check.id,
        verdict=check.verdict,
        claims=check.claims,
        conflict=output.conflict,
    )
