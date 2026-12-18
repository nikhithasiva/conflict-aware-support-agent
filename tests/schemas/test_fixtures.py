import json
from pathlib import Path

from evalkit.models import Report
from harness.models import TraceEvent
from schemas.bundle import WebBundle
from schemas.common import Action, MetricName
from schemas.ticket import TicketGroup


def load_bundle(fixtures_directory: Path) -> WebBundle:
    return WebBundle.model_validate_json((fixtures_directory / "bundle.json").read_text())


def test_trace_fixture_validates_line_by_line(fixtures_directory: Path) -> None:
    lines = (fixtures_directory / "trace.jsonl").read_text().splitlines()
    events = [TraceEvent.model_validate_json(line) for line in lines]
    assert [event.step for event in events] == ["classify", "retrieve", "check", "check", "act"]
    assert {event.trace_id for event in events} == {"agent-t-017-r1"}
    assert [event.attempt for event in events if event.step == "check"] == [1, 2]


def test_report_fixture_validates_and_uses_known_metric_names(fixtures_directory: Path) -> None:
    report = Report.model_validate_json((fixtures_directory / "report.json").read_text())
    known = {name.value for name in MetricName}
    for pipeline_report in report.pipelines.values():
        assert len(pipeline_report.repeats) == 3
        for repeat in pipeline_report.repeats:
            assert set(repeat.metrics) <= known
    assert set(report.pipelines) == {"plain", "agent"}


def test_bundle_fixture_covers_groups_and_both_pipelines(fixtures_directory: Path) -> None:
    bundle = load_bundle(fixtures_directory)
    assert bundle.product_name == "Tallybrook"
    assert {ticket.group for ticket in bundle.tickets} == set(TicketGroup)
    assert {(run.pipeline, run.repeat) for run in bundle.runs} == {
        (pipeline, repeat) for pipeline in ("plain", "agent") for repeat in (1, 2, 3)
    }


def test_bundle_fixture_has_a_trace_for_every_result(fixtures_directory: Path) -> None:
    bundle = load_bundle(fixtures_directory)
    for run in bundle.runs:
        for result in run.results:
            assert result.trace_id in bundle.traces
            assert {event.trace_id for event in bundle.traces[result.trace_id]} == {result.trace_id}


def test_bundle_fixture_shows_the_refund_example(fixtures_directory: Path) -> None:
    bundle = load_bundle(fixtures_directory)
    results = {
        (run.pipeline, run.repeat, result.ticket_id): result
        for run in bundle.runs
        for result in run.results
    }
    agent = results[("agent", 1, "t-017")]
    assert agent.action is Action.ESCALATE_CONFLICT
    assert agent.flagged_pair is not None
    assert (agent.flagged_pair.article_a, agent.flagged_pair.article_b) == (
        "billing-faq",
        "refunds-policy",
    )
    assert results[("plain", 1, "t-017")].action is Action.ANSWER
    assert results[("agent", 1, "t-036")].action is Action.ESCALATE_NO_COVERAGE
    assert results[("agent", 1, "t-005")].action is Action.ANSWER


def test_bundle_report_matches_report_fixture(fixtures_directory: Path) -> None:
    bundle = load_bundle(fixtures_directory)
    report = Report.model_validate_json((fixtures_directory / "report.json").read_text())
    assert bundle.report == report


def test_fixtures_are_stored_as_the_models_serialise_them(fixtures_directory: Path) -> None:
    text = (fixtures_directory / "bundle.json").read_text()
    reserialised = json.dumps(
        load_bundle(fixtures_directory).model_dump(mode="json"), indent=2, ensure_ascii=False
    )
    assert json.loads(text) == json.loads(reserialised)
