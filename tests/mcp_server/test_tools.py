"""The happy path of each of the 13 tools, through the typed in-process methods."""

import sqlite3
from collections.abc import Callable
from types import ModuleType

import pytest

from mcp_server.catalog import TOOL_SPECS, ToolName
from mcp_server.models import (
    AddInternalNoteRequest,
    CheckPolicyRequest,
    EscalateTicketRequest,
    GetArticleRequest,
    GetInvoiceRequest,
    ProposeBillingEmailChangeRequest,
    ProposeRefundRequest,
    ReplyRequest,
    SearchArticlesRequest,
    TicketRequest,
)
from mcp_server.service import HelpDesk
from store import repo

TICKET = TicketRequest(ticket_id="tk-001")


def test_every_tool_name_has_a_method_and_a_spec(desk: HelpDesk) -> None:
    assert set(TOOL_SPECS) == set(ToolName)
    assert len(ToolName) == 13
    for name in ToolName:
        assert callable(getattr(desk, name))
        arguments = {"ticket_id": "tk-001"}
        result = desk.call(name, arguments)
        assert result.ok or result.error is not None and result.error.code != "not_found"


def test_search_articles(desk: HelpDesk) -> None:
    request = SearchArticlesRequest(ticket_id="tk-001", query="refund after being charged")
    passages = desk.search_articles(request).unwrap().passages
    assert len(passages) == 6
    assert all(p.article_id and p.title and p.heading and p.text for p in passages)


def test_get_article(desk: HelpDesk) -> None:
    found = desk.search_articles(SearchArticlesRequest(ticket_id="tk-001", query="refunds"))
    article_id = found.unwrap().passages[0].article_id
    article = desk.get_article(GetArticleRequest(ticket_id="tk-001", article_id=article_id))
    assert article.unwrap().id == article_id
    unknown = desk.get_article(GetArticleRequest(ticket_id="tk-001", article_id="no-such"))
    assert unknown.error is not None and unknown.error.code == "not_found"


def test_get_ticket_marks_internal_notes(desk: HelpDesk) -> None:
    data = desk.get_ticket(TicketRequest(ticket_id="tk-005")).unwrap()
    assert data.ticket.id == "tk-005"
    assert [message.internal for message in data.messages] == [False, True]


def test_get_customer(desk: HelpDesk) -> None:
    assert desk.get_customer(TICKET).unwrap().id == "cus-001"


def test_list_invoices(desk: HelpDesk) -> None:
    assert len(desk.list_invoices(TICKET).unwrap().invoices) == 4


def test_get_invoice(desk: HelpDesk) -> None:
    request = GetInvoiceRequest(ticket_id="tk-005", invoice_id="inv-232")
    data = desk.get_invoice(request).unwrap()
    assert [refund.amount_cents for refund in data.refunds] == [1000, 900]
    assert (data.pending_refund_cents, data.remaining_refundable_cents) == (0, 2000)


@pytest.mark.parametrize("verdict", ["consistent", "conflict", "no_coverage"])
def test_check_policy_stores_the_verdict(
    desk: HelpDesk, chat: object, connection: sqlite3.Connection, verdict: str
) -> None:
    chat.verdict = verdict  # type: ignore[attr-defined]
    request = CheckPolicyRequest(ticket_id="tk-001", question="Can a monthly payment be refunded?")
    data = desk.check_policy(request).unwrap()
    stored = repo.get_policy_check(connection, data.policy_check_id)
    assert (stored.verdict, stored.claims, stored.ticket_id) == (verdict, data.claims, "tk-001")
    assert (data.conflict is not None) == (verdict == "conflict")


def test_check_policy_that_fails_verification_twice_stores_nothing(
    desk: HelpDesk, chat: object, connection: sqlite3.Connection
) -> None:
    chat.make_up_quotes = True  # type: ignore[attr-defined]
    request = CheckPolicyRequest(ticket_id="tk-001", question="Can I get a refund?")
    result = desk.check_policy(request)
    assert result.error is not None and result.error.code == "policy_check_failed"
    assert chat.calls == 2  # type: ignore[attr-defined]
    assert connection.execute("SELECT count(*) FROM policy_checks").fetchone()[0] == 0
    [entry] = repo.list_audit_entries(connection)
    assert entry.result_status == "policy_check_failed"


def test_check_policy_reports_a_model_failure(
    make_desk: Callable[..., HelpDesk], chat: object, fakes: ModuleType
) -> None:
    def unavailable(*_: object) -> None:
        raise RuntimeError("no credit")

    chat.complete = unavailable  # type: ignore[attr-defined]
    request = CheckPolicyRequest(ticket_id="tk-001", question="Can I get a refund?")
    result = make_desk().check_policy(request)
    assert result.error is not None and result.error.code == "policy_check_failed"


def test_list_pending_actions(desk: HelpDesk) -> None:
    assert desk.list_pending_actions(TICKET).unwrap().actions == []
    desk.propose_billing_email_change(
        ProposeBillingEmailChangeRequest(
            ticket_id="tk-001",
            new_email="books@example.net",
            reason="Asked.",
            idempotency_key="e-1",
        )
    )
    [action] = desk.list_pending_actions(TICKET).unwrap().actions
    assert (action.type, action.status) == ("billing_email_change", "pending")


def test_reply_to_ticket(desk: HelpDesk, connection: sqlite3.Connection) -> None:
    request = ReplyRequest(ticket_id="tk-001", body="We are on it.", idempotency_key="r-1")
    data = desk.reply_to_ticket(request).unwrap()
    last = repo.get_ticket_with_messages(connection, "tk-001").messages[-1]
    assert (last.id, last.author, last.internal) == (data.message_id, "agent", False)
    assert data.ticket_status == "answered"


def test_escalate_ticket(desk: HelpDesk, connection: sqlite3.Connection) -> None:
    request = EscalateTicketRequest(
        ticket_id="tk-001", reason="Articles disagree.", note="See both.", idempotency_key="x-1"
    )
    assert desk.escalate_ticket(request).unwrap().ticket_status == "escalated"
    last = repo.get_ticket_with_messages(connection, "tk-001").messages[-1]
    assert last.internal
    assert "Articles disagree." in last.body and "See both." in last.body


def test_add_internal_note(desk: HelpDesk, connection: sqlite3.Connection) -> None:
    request = AddInternalNoteRequest(ticket_id="tk-001", body="Checked.", idempotency_key="n-1")
    assert desk.add_internal_note(request).unwrap().ticket_status == "open"
    assert repo.get_ticket_with_messages(connection, "tk-001").messages[-1].internal


def test_propose_refund_after_a_real_policy_check(desk: HelpDesk) -> None:
    check = desk.check_policy(
        CheckPolicyRequest(ticket_id="tk-001", question="Can a monthly payment be refunded?")
    ).unwrap()
    proposal = desk.propose_refund(
        ProposeRefundRequest(
            ticket_id="tk-001",
            invoice_id="inv-205",
            amount_cents=3900,
            policy_check_id=check.policy_check_id,
            reason="Charged after cancelling.",
            idempotency_key="p-1",
        )
    ).unwrap()
    assert (proposal.action_id, proposal.status, proposal.ticket_status) == (
        "a-1",
        "pending",
        "pending_approval",
    )


def test_invalid_input_names_the_field_but_not_the_value(desk: HelpDesk) -> None:
    arguments = {
        "ticket_id": "tk-001",
        "new_email": "secret-value",
        "reason": "Asked.",
        "idempotency_key": "e-1",
    }
    error = desk.call("propose_billing_email_change", arguments).error
    assert error is not None and error.code == "invalid_input"
    assert "new_email" in error.message and "secret-value" not in error.message
