"""The help desk: the 13 tools as methods, independent of any transport.

Every call, typed or raw, takes one path: validate, run inside a transaction, write exactly one
audit row, and return a `ToolResult`. Nothing is raised to the caller.
"""

import logging
import sqlite3
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, JsonValue, ValidationError

from mcp_server import audit, reads, writes
from mcp_server.audit import OK_STATUS, Actor, AuditedCall, jsonable_arguments
from mcp_server.catalog import ToolName
from mcp_server.clock import Clock
from mcp_server.context import CallContext, Commit
from mcp_server.errors import ErrorCode, ErrorDetail, Refused, ToolResult
from mcp_server.models import (
    AddInternalNoteRequest,
    CheckPolicyRequest,
    EscalateTicketRequest,
    GetArticleRequest,
    GetInvoiceRequest,
    InvoiceData,
    InvoiceList,
    MessageData,
    PassageList,
    PendingActionList,
    PolicyCheckData,
    ProposalData,
    ProposeBillingEmailChangeRequest,
    ProposeRefundRequest,
    ReplyRequest,
    SearchArticlesRequest,
    TicketData,
    TicketRequest,
)
from mcp_server.policy_check import PolicyChecker
from pipeline.retrieve import Retriever
from schemas.article import Article
from store.db import connect, transaction
from store.models import Customer

logger = logging.getLogger(__name__)

UNKNOWN_TOOL = "unknown"


@dataclass(frozen=True)
class _Operation[Request: TicketRequest, Data: BaseModel]:
    name: ToolName
    request_type: type[Request]
    prepare: Callable[[CallContext, Request], Commit[Data]]


def _immediate[Request: TicketRequest, Data: BaseModel](
    name: ToolName,
    request_type: type[Request],
    run: Callable[[CallContext, Request], Data],
) -> _Operation[Request, Data]:
    """An operation with no work outside the transaction."""
    return _Operation(name, request_type, lambda context, request: lambda: run(context, request))


_SEARCH_ARTICLES = _immediate(
    ToolName.SEARCH_ARTICLES, SearchArticlesRequest, reads.search_articles
)
_GET_ARTICLE = _immediate(ToolName.GET_ARTICLE, GetArticleRequest, reads.get_article)
_GET_TICKET = _immediate(ToolName.GET_TICKET, TicketRequest, reads.get_ticket)
_GET_CUSTOMER = _immediate(ToolName.GET_CUSTOMER, TicketRequest, reads.get_customer)
_LIST_INVOICES = _immediate(ToolName.LIST_INVOICES, TicketRequest, reads.list_invoices)
_GET_INVOICE = _immediate(ToolName.GET_INVOICE, GetInvoiceRequest, reads.get_invoice)
_CHECK_POLICY = _Operation(ToolName.CHECK_POLICY, CheckPolicyRequest, reads.check_policy)
_LIST_PENDING = _immediate(ToolName.LIST_PENDING_ACTIONS, TicketRequest, reads.list_pending_actions)
_REPLY = _immediate(ToolName.REPLY_TO_TICKET, ReplyRequest, writes.reply_to_ticket)
_ESCALATE = _immediate(ToolName.ESCALATE_TICKET, EscalateTicketRequest, writes.escalate_ticket)
_ADD_NOTE = _immediate(ToolName.ADD_INTERNAL_NOTE, AddInternalNoteRequest, writes.add_internal_note)
_PROPOSE_REFUND = _immediate(ToolName.PROPOSE_REFUND, ProposeRefundRequest, writes.propose_refund)
_PROPOSE_EMAIL = _immediate(
    ToolName.PROPOSE_BILLING_EMAIL_CHANGE,
    ProposeBillingEmailChangeRequest,
    writes.propose_billing_email_change,
)


class HelpDesk:
    """The tools, bound to a database, a clock, the models and the identity of the caller.

    Given a path, each call opens its own connection, so calls may come from any thread. Given a
    connection (an in-memory scenario), calls must come from the thread that opened it.
    """

    def __init__(
        self,
        database: Path | sqlite3.Connection,
        *,
        clock: Clock,
        retriever: Retriever,
        articles: Sequence[Article],
        checker: PolicyChecker,
        actor: Actor,
    ) -> None:
        self._database = database
        self._clock = clock
        self._retriever = retriever
        self._articles = {article.id: article for article in articles}
        self._checker = checker
        self._actor = actor
        self._by_name: dict[str, Callable[[Mapping[str, object]], ToolResult[BaseModel]]] = {
            ToolName.SEARCH_ARTICLES: self._runner(_SEARCH_ARTICLES),
            ToolName.GET_ARTICLE: self._runner(_GET_ARTICLE),
            ToolName.GET_TICKET: self._runner(_GET_TICKET),
            ToolName.GET_CUSTOMER: self._runner(_GET_CUSTOMER),
            ToolName.LIST_INVOICES: self._runner(_LIST_INVOICES),
            ToolName.GET_INVOICE: self._runner(_GET_INVOICE),
            ToolName.CHECK_POLICY: self._runner(_CHECK_POLICY),
            ToolName.LIST_PENDING_ACTIONS: self._runner(_LIST_PENDING),
            ToolName.REPLY_TO_TICKET: self._runner(_REPLY),
            ToolName.ESCALATE_TICKET: self._runner(_ESCALATE),
            ToolName.ADD_INTERNAL_NOTE: self._runner(_ADD_NOTE),
            ToolName.PROPOSE_REFUND: self._runner(_PROPOSE_REFUND),
            ToolName.PROPOSE_BILLING_EMAIL_CHANGE: self._runner(_PROPOSE_EMAIL),
        }

    def call(self, name: str, arguments: Mapping[str, object]) -> ToolResult[BaseModel]:
        """Call a tool by name with unvalidated arguments, as a model produces them."""
        runner = self._by_name.get(name)
        if runner is not None:
            return runner(arguments)
        with self._connection() as connection, transaction(connection):
            call = self._audited(name or UNKNOWN_TOOL, jsonable_arguments(arguments))
            audit.record(connection, call, ErrorCode.NOT_FOUND)
        return _failed(ErrorCode.NOT_FOUND, "No such tool.")

    def search_articles(self, request: SearchArticlesRequest) -> ToolResult[PassageList]:
        return self._run(_SEARCH_ARTICLES, request.model_dump(mode="json"))

    def get_article(self, request: GetArticleRequest) -> ToolResult[Article]:
        return self._run(_GET_ARTICLE, request.model_dump(mode="json"))

    def get_ticket(self, request: TicketRequest) -> ToolResult[TicketData]:
        return self._run(_GET_TICKET, request.model_dump(mode="json"))

    def get_customer(self, request: TicketRequest) -> ToolResult[Customer]:
        return self._run(_GET_CUSTOMER, request.model_dump(mode="json"))

    def list_invoices(self, request: TicketRequest) -> ToolResult[InvoiceList]:
        return self._run(_LIST_INVOICES, request.model_dump(mode="json"))

    def get_invoice(self, request: GetInvoiceRequest) -> ToolResult[InvoiceData]:
        return self._run(_GET_INVOICE, request.model_dump(mode="json"))

    def check_policy(self, request: CheckPolicyRequest) -> ToolResult[PolicyCheckData]:
        return self._run(_CHECK_POLICY, request.model_dump(mode="json"))

    def list_pending_actions(self, request: TicketRequest) -> ToolResult[PendingActionList]:
        return self._run(_LIST_PENDING, request.model_dump(mode="json"))

    def reply_to_ticket(self, request: ReplyRequest) -> ToolResult[MessageData]:
        return self._run(_REPLY, request.model_dump(mode="json"))

    def escalate_ticket(self, request: EscalateTicketRequest) -> ToolResult[MessageData]:
        return self._run(_ESCALATE, request.model_dump(mode="json"))

    def add_internal_note(self, request: AddInternalNoteRequest) -> ToolResult[MessageData]:
        return self._run(_ADD_NOTE, request.model_dump(mode="json"))

    def propose_refund(self, request: ProposeRefundRequest) -> ToolResult[ProposalData]:
        return self._run(_PROPOSE_REFUND, request.model_dump(mode="json"))

    def propose_billing_email_change(
        self, request: ProposeBillingEmailChangeRequest
    ) -> ToolResult[ProposalData]:
        return self._run(_PROPOSE_EMAIL, request.model_dump(mode="json"))

    def _runner[Request: TicketRequest, Data: BaseModel](
        self, operation: _Operation[Request, Data]
    ) -> Callable[[Mapping[str, object]], ToolResult[BaseModel]]:
        def run(arguments: Mapping[str, object]) -> ToolResult[BaseModel]:
            result = self._run(operation, arguments)
            return ToolResult[BaseModel](ok=result.ok, data=result.data, error=result.error)

        return run

    def _run[Request: TicketRequest, Data: BaseModel](
        self, operation: _Operation[Request, Data], arguments: Mapping[str, object]
    ) -> ToolResult[Data]:
        call = self._audited(operation.name, jsonable_arguments(arguments))
        with self._connection() as connection:
            context = CallContext(
                connection, call.at, self._retriever, self._articles, self._checker
            )
            commit: Commit[Data] | None = None
            failure: ToolResult[Data] | None = None
            try:
                commit = operation.prepare(context, _validated(operation.request_type, arguments))
            except Exception as error:  # noqa: BLE001 - every failure must be audited
                failure = _failure(operation.name, error)
            with transaction(connection):
                result = failure or _committed(connection, operation.name, commit)
                status = OK_STATUS if result.error is None else result.error.code
                audit.record(connection, call, status)
        return result

    def _audited(self, tool: str, arguments: dict[str, JsonValue]) -> AuditedCall:
        ticket_id = arguments.get("ticket_id")
        if not isinstance(ticket_id, str) or not ticket_id:
            ticket_id = None
        return AuditedCall(self._actor, tool, arguments, ticket_id, self._clock.now())

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        if isinstance(self._database, sqlite3.Connection):
            yield self._database
            return
        with closing(connect(self._database)) as connection:
            yield connection


def _validated[Request: TicketRequest](
    request_type: type[Request], arguments: Mapping[str, object]
) -> Request:
    try:
        return request_type.model_validate(dict(arguments))
    except ValidationError as error:
        raise _invalid(error) from error


def _invalid(error: ValidationError) -> Refused:
    """Names the fields and what is wrong with them, never the values that were sent."""
    problems = error.errors(include_url=False, include_input=False)
    if any(p["loc"] == ("policy_check_id",) and p["type"] == "missing" for p in problems):
        return Refused(
            ErrorCode.POLICY_CHECK_REQUIRED,
            "propose_refund needs a policy_check_id. Run check_policy first.",
        )
    detail = "; ".join(f"{'.'.join(map(str, p['loc']))}: {p['msg']}" for p in problems)
    return Refused(ErrorCode.INVALID_INPUT, f"Invalid arguments. {detail}")


def _committed[Data: BaseModel](
    connection: sqlite3.Connection, tool: ToolName, commit: Commit[Data] | None
) -> ToolResult[Data]:
    """Run the work in a savepoint, so a failure undoes its writes but keeps the audit row."""
    assert commit is not None
    try:
        with transaction(connection):
            return ToolResult(ok=True, data=commit())
    except Exception as error:  # noqa: BLE001 - every failure must be audited
        return _failure(tool, error)


def _failure[Data: BaseModel](tool: ToolName, error: Exception) -> ToolResult[Data]:
    if isinstance(error, Refused):
        return _failed(error.code, error.message)
    logger.error("tool %s raised", tool, exc_info=error)
    return _failed(ErrorCode.INTERNAL_ERROR, "The tool failed unexpectedly. Nothing was changed.")


def _failed[Data: BaseModel](code: ErrorCode, message: str) -> ToolResult[Data]:
    return ToolResult(ok=False, error=ErrorDetail(code=code, message=message))
