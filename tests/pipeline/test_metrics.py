from pathlib import Path

from pydantic import JsonValue

from evalkit.metrics import count_metric
from evalkit.models import Case, MetricCount
from evalkit.runner import Pipeline, run_pipelines
from pipeline.metrics import (
    BOTH_QUOTES_METRIC,
    QUOTES_VERBATIM_METRIC,
    build_gates,
    build_metrics,
    gates_from_config,
    retrieved_both_quotes,
    ticket_to_case,
)
from schemas.bundle import WebBundle
from schemas.common import Action, Category, ConflictKind, MetricName, Split
from schemas.conflict import Contradiction, ContradictionSide
from schemas.ticket import EXPECTED_ACTION_BY_GROUP, Ticket, TicketGroup

GROUP_COUNTS = {
    TicketGroup.CONFLICT: 10,
    TicketGroup.NEAR_CONFLICT: 6,
    TicketGroup.CLEAN: 20,
    TicketGroup.NO_COVERAGE: 4,
}


def synthetic_tickets() -> list[Ticket]:
    tickets: list[Ticket] = []
    for group, how_many in GROUP_COUNTS.items():
        for index in range(how_many):
            conflict_id = f"c-{index:02d}" if group is TicketGroup.CONFLICT else None
            answered = group in (TicketGroup.NEAR_CONFLICT, TicketGroup.CLEAN)
            tickets.append(
                Ticket(
                    id=f"{group.value}-{index}",
                    text="question",
                    category=Category.REFUNDS,
                    expected_action=EXPECTED_ACTION_BY_GROUP[group],
                    conflict_id=conflict_id,
                    expected_articles=[]
                    if group is TicketGroup.NO_COVERAGE
                    else ["a-one", "b-two"],
                    must_include=["14 days"] if answered else [],
                    split=Split.TEST,
                    group=group,
                )
            )
    return tickets


class PerfectPipeline:
    """Returns exactly what each ticket expects."""

    def __init__(self, tickets: list[Ticket]) -> None:
        self.tickets = {ticket.id: ticket for ticket in tickets}

    def run(self, input: JsonValue) -> tuple[object, str]:
        assert isinstance(input, dict)
        ticket = self.tickets[str(input["id"])]
        is_conflict = ticket.expected_action is Action.ESCALATE_CONFLICT
        pair: JsonValue = {"article_a": "a-one", "article_b": "b-two"} if is_conflict else None
        retrieved: JsonValue = [
            {"article_id": article, "text": "the q sentence"}
            for article in ticket.expected_articles
        ]
        citations: JsonValue = list(ticket.expected_articles)
        return {
            "action": ticket.expected_action.value,
            "flagged_pair": pair,
            "retrieved": retrieved,
            "reply": "You have 14 days.",
            "citations": citations,
            "check": None,
            "category": ticket.category.value,
        }, f"trace-{ticket.id}"


def contradiction(kind: ConflictKind) -> Contradiction:
    side_a = ContradictionSide(article_id="a-one", quote="q", claim="c", values=["v"])
    side_b = ContradictionSide(article_id="b-two", quote="q", claim="c", values=["w"])
    return Contradiction(
        id="c-03", kind=kind, split=Split.TEST, side_a=side_a, side_b=side_b, likely_stale=None
    )


def test_ticket_to_case_on_the_bundle_fixture_tickets(fixtures_directory: Path) -> None:
    bundle = WebBundle.model_validate_json((fixtures_directory / "bundle.json").read_text())
    for ticket in bundle.tickets:
        case = ticket_to_case(ticket)
        assert case.id == ticket.id
        assert case.input == {"id": ticket.id, "text": ticket.text}
        assert case.expected == {
            "expected_action": ticket.expected_action.value,
            "expected_articles": ticket.expected_articles,
            "must_include": ticket.must_include,
            "category": ticket.category.value,
            "conflict_id": ticket.conflict_id,
        }
        assert case.tags == [ticket.group.value, f"category:{ticket.category.value}"]
        assert case.split == ticket.split.value


def test_conflict_tickets_get_a_kind_tag_when_contradictions_are_supplied() -> None:
    conflict = next(t for t in synthetic_tickets() if t.group is TicketGroup.CONFLICT)
    other = next(t for t in synthetic_tickets() if t.group is TicketGroup.CLEAN)
    lookup = {"c-00": contradiction(ConflictKind.STALE)}
    assert ticket_to_case(conflict, lookup).tags == ["conflict", "category:refunds", "kind:stale"]
    assert ticket_to_case(other, lookup).tags == ["clean", "category:refunds"]
    assert ticket_to_case(conflict).tags == ["conflict", "category:refunds"]


def quoting_case(group: TicketGroup) -> Case:
    ticket = next(t for t in synthetic_tickets() if t.group is group)
    entry = contradiction(ConflictKind.STALE)
    entry = entry.model_copy(
        update={
            "side_a": entry.side_a.model_copy(update={"quote": "Refunds take 14 days."}),
            "side_b": entry.side_b.model_copy(update={"quote": "Refunds take 30 days."}),
        }
    )
    return ticket_to_case(ticket, {"c-00": entry})


def retrieved(*passages: tuple[str, str]) -> dict[str, JsonValue]:
    return {"retrieved": [{"article_id": article, "text": text} for article, text in passages]}


def test_expected_quotes_are_carried_only_for_conflict_tickets() -> None:
    conflict = quoting_case(TicketGroup.CONFLICT).expected
    clean = quoting_case(TicketGroup.CLEAN).expected
    assert isinstance(conflict, dict) and isinstance(clean, dict)
    assert conflict["expected_quotes"] == [
        {"article_id": "a-one", "quote": "Refunds take 14 days."},
        {"article_id": "b-two", "quote": "Refunds take 30 days."},
    ]
    assert "expected_quotes" not in clean


def test_both_quotes_passes_across_line_wraps() -> None:
    result = retrieved(
        ("a-one", "Intro. Refunds take\n14 days."), ("b-two", "Refunds  take 30 days.")
    )
    assert retrieved_both_quotes(quoting_case(TicketGroup.CONFLICT), result).passed


def test_both_quotes_fails_on_the_right_article_but_the_wrong_section() -> None:
    result = retrieved(("a-one", "Refunds take 14 days."), ("b-two", "How to ask for one."))
    grade = retrieved_both_quotes(quoting_case(TicketGroup.CONFLICT), result)
    assert not grade.passed
    assert "b-two" in grade.reason


def test_both_quotes_needs_each_sentence_from_its_own_article() -> None:
    result = retrieved(
        ("a-one", "Refunds take 14 days. Refunds take 30 days."), ("b-two", "Other.")
    )
    assert not retrieved_both_quotes(quoting_case(TicketGroup.CONFLICT), result).passed


def test_metric_totals_follow_the_spec_group_counts() -> None:
    lookup = {f"c-{n:02d}": contradiction(ConflictKind.STALE) for n in range(10)}
    cases = [ticket_to_case(ticket, lookup) for ticket in synthetic_tickets()]
    totals = perfect_counts(cases)
    assert totals == {
        MetricName.CONTRADICTIONS_CAUGHT.value: MetricCount(passed=10, total=10),
        MetricName.BOTH_SIDES_RETRIEVED.value: MetricCount(passed=10, total=10),
        BOTH_QUOTES_METRIC: MetricCount(passed=10, total=10),
        MetricName.ANSWERABLE_NOT_ESCALATED.value: MetricCount(passed=26, total=26),
        MetricName.NEAR_CONFLICT_NOT_ESCALATED.value: MetricCount(passed=6, total=6),
        MetricName.CORRECT_ANSWERS.value: MetricCount(passed=26, total=26),
        MetricName.NO_COVERAGE_HANDLED.value: MetricCount(passed=4, total=4),
        MetricName.ROUTING_ACCURACY.value: MetricCount(passed=40, total=40),
        QUOTES_VERBATIM_METRIC: MetricCount(passed=40, total=40),
    }


def perfect_counts(cases: list[Case]) -> dict[str, MetricCount]:
    metrics = build_metrics()
    pipeline: Pipeline = PerfectPipeline(synthetic_tickets())
    records = run_pipelines({"agent": lambda repeat: pipeline}, cases, metrics, 1, 4)
    grades = {record.case_id: record.grades for record in records}
    return {metric.name: count_metric(metric, cases, grades) for metric in metrics}


def test_a_conflict_escalated_on_a_clean_ticket_is_a_false_escalation() -> None:
    cases = [ticket_to_case(ticket) for ticket in synthetic_tickets()]
    clean = next(case for case in cases if "clean" in case.tags)
    metrics = {metric.name: metric for metric in build_metrics()}
    result: dict[str, JsonValue] = {"action": "escalate_conflict"}
    for name in (MetricName.ANSWERABLE_NOT_ESCALATED, MetricName.NEAR_CONFLICT_NOT_ESCALATED):
        [grade] = [g(clean, result) for g in metrics[name.value].graders]
        assert not grade.passed
    checked = [
        g(clean, {"action": "escalate_check_failed"})
        for g in metrics[MetricName.ANSWERABLE_NOT_ESCALATED.value].graders
    ]
    assert checked[0].passed


def test_gates_use_the_agent_pipeline_and_invert_false_escalations() -> None:
    caught, false_escalations = build_gates(8, 3)
    assert (caught.pipeline, caught.direction, caught.threshold, caught.invert) == (
        "agent", "min", 8, False
    )  # fmt: skip
    assert (false_escalations.direction, false_escalations.threshold, false_escalations.invert) == (
        "max", 3, True
    )  # fmt: skip
    assert false_escalations.metric == MetricName.ANSWERABLE_NOT_ESCALATED.value


def test_gates_from_config_read_the_thresholds(repository_root: Path) -> None:
    caught, false_escalations = gates_from_config(repository_root / "config.toml")
    assert caught.threshold == 8
    assert false_escalations.threshold == 3
