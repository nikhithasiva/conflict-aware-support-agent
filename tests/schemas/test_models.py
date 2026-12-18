from typing import Any

import pytest
from pydantic import ValidationError

from evalkit.models import GateResult, MetricCount
from harness.models import TraceEvent
from schemas.article import Passage
from schemas.common import Action
from schemas.conflict import Contradiction, FlaggedPair
from schemas.ticket import Ticket, TicketGroup

TICKET: dict[str, Any] = {
    "id": "t-017",
    "text": "Can I still get my money back?",
    "category": "refunds",
    "expected_action": "escalate_conflict",
    "conflict_id": "c-03",
    "expected_articles": ["refunds-policy", "billing-faq"],
    "must_include": [],
    "split": "test",
    "group": "conflict",
}


def test_ticket_loads_from_json_strings() -> None:
    ticket = Ticket.model_validate(TICKET)
    assert ticket.group is TicketGroup.CONFLICT
    assert ticket.expected_action is Action.ESCALATE_CONFLICT


def test_ticket_rejects_unknown_field() -> None:
    with pytest.raises(ValidationError):
        Ticket.model_validate({**TICKET, "priority": "high"})


def test_ticket_rejects_wrong_scalar_type() -> None:
    with pytest.raises(ValidationError):
        Ticket.model_validate({**TICKET, "text": 5})


def test_ticket_group_must_match_expected_action() -> None:
    with pytest.raises(ValidationError, match="requires expected_action"):
        Ticket.model_validate({**TICKET, "group": "clean", "conflict_id": None})


@pytest.mark.parametrize(
    ("group", "action", "conflict_id"),
    [("clean", "answer", "c-03"), ("conflict", "escalate_conflict", None)],
)
def test_ticket_conflict_id_only_for_conflict_group(
    group: str, action: str, conflict_id: str | None
) -> None:
    payload = {**TICKET, "group": group, "expected_action": action, "conflict_id": conflict_id}
    with pytest.raises(ValidationError, match="conflict_id"):
        Ticket.model_validate(payload)


def test_passage_id_must_match_article_id() -> None:
    payload = {
        "passage_id": "billing-faq#2",
        "article_id": "refunds-policy",
        "title": "Refund policy",
        "updated": "2026-03-09",
        "heading": "Refund window",
        "text": "Refunds are available within 14 days of purchase.",
    }
    with pytest.raises(ValidationError, match="passage_id"):
        Passage.model_validate(payload)
    assert Passage.model_validate({**payload, "passage_id": "refunds-policy#2"}).heading


def test_flagged_pair_is_order_independent_and_sorted() -> None:
    assert FlaggedPair.of("b-article", "a-article") == FlaggedPair.of("a-article", "b-article")
    with pytest.raises(ValidationError):
        FlaggedPair(article_a="b-article", article_b="a-article")


def test_contradiction_pair_and_validation() -> None:
    side_a = {
        "article_id": "refunds-policy",
        "quote": "14 days.",
        "claim": "14",
        "values": ["14 days"],
    }
    side_b = {
        "article_id": "billing-faq",
        "quote": "30 days.",
        "claim": "30",
        "values": ["30 days"],
    }
    payload: dict[str, Any] = {
        "id": "c-03",
        "kind": "numeric",
        "split": "test",
        "side_a": side_a,
        "side_b": side_b,
        "likely_stale": "billing-faq",
    }
    contradiction = Contradiction.model_validate(payload)
    assert contradiction.pair == FlaggedPair.of("billing-faq", "refunds-policy")
    with pytest.raises(ValidationError, match="likely_stale"):
        Contradiction.model_validate({**payload, "likely_stale": "other-article"})
    with pytest.raises(ValidationError, match="different articles"):
        Contradiction.model_validate({**payload, "side_b": side_a})


def test_trace_event_rejects_negative_duration_and_zero_attempt() -> None:
    base: dict[str, Any] = {
        "trace_id": "x",
        "step": "classify",
        "input": {},
        "output": {},
        "duration_ms": 1.0,
        "input_tokens": 0,
        "output_tokens": 0,
        "cost_usd": 0.0,
        "cache_hit": False,
        "attempt": 1,
        "status": "ok",
        "error": None,
    }
    assert TraceEvent.model_validate(base).step == "classify"
    with pytest.raises(ValidationError):
        TraceEvent.model_validate({**base, "duration_ms": -1})
    with pytest.raises(ValidationError):
        TraceEvent.model_validate({**base, "attempt": 0})


def test_metric_count_rejects_passed_above_total() -> None:
    with pytest.raises(ValidationError):
        MetricCount(passed=11, total=10)


def test_gate_result_must_agree_with_threshold() -> None:
    with pytest.raises(ValidationError):
        GateResult(
            gate="contradictions_caught",
            pipeline="agent",
            direction="min",
            threshold=8,
            observed=7,
            out_of=10,
            passed=True,
        )
