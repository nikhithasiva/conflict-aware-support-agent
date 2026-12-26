"""This build's metrics, gates and ticket-to-case conversion, on top of `evalkit`."""

import tomllib
from collections.abc import Mapping
from pathlib import Path

from evalkit.gate import GateSpec
from evalkit.graders import (
    Verdict,
    action_match,
    as_objects,
    as_text,
    category_match,
    citation_expected,
    conflict_pair_match,
    expected_field,
    grader,
    must_include,
    normalise_whitespace,
    quotes_verbatim,
    result_field,
    retrieved_both_sides,
)
from evalkit.jsonutil import JsonObject
from evalkit.metrics import Metric
from evalkit.models import Case
from schemas.common import Action, MetricName, Split
from schemas.conflict import Contradiction
from schemas.ticket import Ticket, TicketGroup

AGENT_PIPELINE = "agent"
CONFLICT = TicketGroup.CONFLICT.value
NEAR_CONFLICT = TicketGroup.NEAR_CONFLICT.value
CLEAN = TicketGroup.CLEAN.value
NO_COVERAGE = TicketGroup.NO_COVERAGE.value
QUOTES_VERBATIM_METRIC = "quotes_verbatim"
BOTH_QUOTES_METRIC = "both_quotes_retrieved"


def ticket_to_case(
    ticket: Ticket, contradictions: Mapping[str, Contradiction] | None = None
) -> Case:
    """Convert a ticket. When `contradictions` (keyed by contradiction id) is supplied, conflict
    tickets also get a `kind:` tag and the two planted sentences as `expected_quotes`."""
    tags = [ticket.group.value, f"category:{ticket.category.value}"]
    expected: JsonObject = {
        "expected_action": ticket.expected_action.value,
        "expected_articles": list(ticket.expected_articles),
        "must_include": list(ticket.must_include),
        "category": ticket.category.value,
        "conflict_id": ticket.conflict_id,
    }
    if contradictions is not None and ticket.conflict_id is not None:
        contradiction = contradictions[ticket.conflict_id]
        tags.append(f"kind:{contradiction.kind.value}")
        expected["expected_quotes"] = [
            {"article_id": side.article_id, "quote": side.quote}
            for side in (contradiction.side_a, contradiction.side_b)
        ]
    return Case(
        id=ticket.id,
        input={"id": ticket.id, "text": ticket.text},
        expected=expected,
        tags=tags,
        split="test" if ticket.split is Split.TEST else "dev",
    )


@grader
def not_escalated_as_conflict(case: Case, result: JsonObject) -> Verdict:
    action = result_field(result, "action")
    escalated = action == Action.ESCALATE_CONFLICT.value
    return not escalated, f"action was {action!r}"


@grader
def retrieved_both_quotes(case: Case, result: JsonObject) -> Verdict:
    """Stricter than `retrieved_both_sides`: each planted sentence itself must be retrieved."""
    wanted = as_objects(expected_field(case, "expected_quotes"), "case.expected.expected_quotes")
    passages = as_objects(result_field(result, "retrieved"), "result.retrieved")
    retrieved = [
        (passage.get("article_id"), normalise_whitespace(as_text(passage.get("text"), "text")))
        for passage in passages
    ]
    missing = [
        side.get("article_id")
        for side in wanted
        if not any(
            article_id == side.get("article_id")
            and normalise_whitespace(as_text(side.get("quote"), "quote")) in text
            for article_id, text in retrieved
        )
    ]
    if missing:
        return False, f"planted sentence not retrieved from: {missing}"
    return True, "both planted sentences retrieved"


def build_metrics() -> list[Metric]:
    """The numbers to report, in report order, plus two diagnostics.

    `both_quotes_retrieved` and `quotes_verbatim` are not in `MetricName` (the page labels unknown
    keys by their raw name). The latter passes vacuously for results without a check, so only
    agent runs can fail it.
    """
    answerable = (NEAR_CONFLICT, CLEAN)
    return [
        Metric(
            MetricName.CONTRADICTIONS_CAUGHT.value,
            (CONFLICT,),
            (action_match, conflict_pair_match),
        ),
        Metric(MetricName.BOTH_SIDES_RETRIEVED.value, (CONFLICT,), (retrieved_both_sides,)),
        Metric(BOTH_QUOTES_METRIC, (CONFLICT,), (retrieved_both_quotes,)),
        Metric(
            MetricName.ANSWERABLE_NOT_ESCALATED.value,
            answerable,
            (not_escalated_as_conflict,),
            label="false escalations (answerable tickets escalated)",
            show_failures=True,
        ),
        Metric(
            MetricName.NEAR_CONFLICT_NOT_ESCALATED.value,
            (NEAR_CONFLICT,),
            (not_escalated_as_conflict,),
            label="near-conflict tickets escalated",
            show_failures=True,
        ),
        Metric(MetricName.CORRECT_ANSWERS.value, answerable, (must_include, citation_expected)),
        Metric(MetricName.NO_COVERAGE_HANDLED.value, (NO_COVERAGE,), (action_match,)),
        Metric(MetricName.ROUTING_ACCURACY.value, (), (category_match,)),
        Metric(QUOTES_VERBATIM_METRIC, (), (quotes_verbatim,)),
    ]


def build_gates(
    contradictions_caught_min: int, false_escalations_max: int, pipeline: str = AGENT_PIPELINE
) -> list[GateSpec]:
    return [
        GateSpec(
            name="contradictions_caught",
            pipeline=pipeline,
            metric=MetricName.CONTRADICTIONS_CAUGHT.value,
            direction="min",
            threshold=contradictions_caught_min,
        ),
        GateSpec(
            name="false_escalations",
            pipeline=pipeline,
            metric=MetricName.ANSWERABLE_NOT_ESCALATED.value,
            direction="max",
            threshold=false_escalations_max,
            invert=True,
        ),
    ]


def gates_from_config(config_path: Path) -> list[GateSpec]:
    """Gate definitions from the `[gate]` table of config.toml, applied to the agent."""
    with config_path.open("rb") as config_file:
        gate = tomllib.load(config_file)["gate"]
    return build_gates(gate["contradictions_caught_min"], gate["false_escalations_max"])
