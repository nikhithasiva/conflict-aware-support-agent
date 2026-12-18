"""Retrieval diagnostic. Development tickets only: it must never be used to tune on the test set."""

from collections.abc import Sequence
from dataclasses import dataclass

from pipeline.retrieve import Retriever
from schemas.common import Split
from schemas.ticket import Ticket, TicketGroup

ANSWERABLE_GROUPS = (TicketGroup.CLEAN, TicketGroup.NEAR_CONFLICT)


@dataclass(frozen=True)
class RetrievalFinding:
    ticket: Ticket
    retrieved_passage_ids: list[str]
    hit: bool
    missing_articles: list[str]


def diagnose_retrieval(tickets: Sequence[Ticket], retriever: Retriever) -> list[RetrievalFinding]:
    """For conflict tickets: are both articles of the pair in the top-k? For answerable tickets:
    is any expected article? Tickets of other groups are skipped. Refuses test-split tickets."""
    if any(ticket.split is not Split.DEV for ticket in tickets):
        raise ValueError("the retrieval diagnostic is for the dev split only")
    return [
        _finding(ticket, retriever)
        for ticket in tickets
        if ticket.group is TicketGroup.CONFLICT or ticket.group in ANSWERABLE_GROUPS
    ]


def _finding(ticket: Ticket, retriever: Retriever) -> RetrievalFinding:
    passages = retriever.retrieve(ticket.text)
    retrieved_articles = {passage.article_id for passage in passages}
    missing = [article for article in ticket.expected_articles if article not in retrieved_articles]
    needs_both = ticket.group is TicketGroup.CONFLICT
    hit = not missing if needs_both else len(missing) < len(ticket.expected_articles)
    return RetrievalFinding(ticket, [passage.passage_id for passage in passages], hit, missing)


def format_findings(findings: Sequence[RetrievalFinding], top_k: int) -> str:
    lines = [f"retrieval diagnostic, dev split, top {top_k}"]
    for finding in findings:
        lines.extend(_format_finding(finding))
    conflicts = [f for f in findings if f.ticket.group is TicketGroup.CONFLICT]
    answerable = [f for f in findings if f.ticket.group in ANSWERABLE_GROUPS]
    lines.append(f"conflict tickets with both sides retrieved: {_ratio(conflicts)}")
    lines.append(f"answerable tickets with an expected article retrieved: {_ratio(answerable)}")
    return "\n".join(lines)


def _format_finding(finding: RetrievalFinding) -> list[str]:
    ticket = finding.ticket
    requirement = "both sides" if ticket.group is TicketGroup.CONFLICT else "an expected article"
    outcome = "ok" if finding.hit else f"MISS (missing {finding.missing_articles})"
    return [
        f"{ticket.id} [{ticket.group.value}] {requirement}: {outcome}",
        f"  expected: {ticket.expected_articles}",
        f"  retrieved: {finding.retrieved_passage_ids}",
    ]


def _ratio(findings: Sequence[RetrievalFinding]) -> str:
    return f"{sum(1 for finding in findings if finding.hit)}/{len(findings)}"
