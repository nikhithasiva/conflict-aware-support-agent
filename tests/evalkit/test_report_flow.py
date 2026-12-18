from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest

from evalkit.failures import format_review, review_failures
from evalkit.gate import GateSpec
from evalkit.metrics import Metric
from evalkit.models import Case, MetricCount, Report
from evalkit.orchestrate import EvalSetup, run_eval
from evalkit.results import read_results
from evalkit.runner import PipelineFactory
from evalkit.testruns import count_test_runs

GATES = [
    GateSpec("caught", "agent", "caught", "min", 1),
    GateSpec("false_escalations", "agent", "false_escalations", "max", 1, invert=True),
]


def count(passed: int, total: int) -> MetricCount:
    return MetricCount(passed=passed, total=total)


def setup_for(
    metrics: Sequence[Metric], gates: Sequence[GateSpec], tmp_path: Path, traces_dir: Path
) -> EvalSetup:
    return EvalSetup(
        metrics=metrics,
        gates=gates,
        runs_dir=tmp_path / "runs",
        traces_dir=traces_dir,
        split="test",
        repeats=2,
        concurrency=3,
    )


@pytest.fixture
def report(
    cases: list[Case],
    metrics: list[Metric],
    fake_factories: Mapping[str, PipelineFactory],
    tmp_path: Path,
    traces_dir: Path,
) -> Report:
    setup = setup_for(metrics, GATES, tmp_path, traces_dir)
    return run_eval(fake_factories, cases, setup, log_test_run=True).report


def test_counts_per_metric_and_repeat_are_never_averaged(report: Report) -> None:
    agent = report.pipelines["agent"].repeats
    plain = report.pipelines["plain"].repeats
    assert [repeat.repeat for repeat in agent] == [1, 2]
    assert [repeat.metrics for repeat in agent] == [
        {"caught": count(2, 2), "false_escalations": count(1, 2), "correct": count(2, 2)},
        {"caught": count(1, 2), "false_escalations": count(2, 2), "correct": count(2, 2)},
    ]
    assert [repeat.metrics for repeat in plain] == [
        {"caught": count(0, 2), "false_escalations": count(2, 2), "correct": count(2, 2)}
    ] * 2


def test_counts_are_broken_down_by_tag(report: Report) -> None:
    first_repeat = report.pipelines["agent"].repeats[0]
    assert first_repeat.by_tag == {
        "clean": {"false_escalations": count(1, 1), "correct": count(1, 1)},
        "conflict": {"caught": count(2, 2)},
        "near_conflict": {"false_escalations": count(0, 1), "correct": count(1, 1)},
    }


def test_medians_come_from_trace_files(report: Report) -> None:
    assert report.pipelines["plain"].median_cost_usd == pytest.approx(0.0075)
    assert report.pipelines["plain"].median_latency_ms == pytest.approx(375.0)
    assert report.pipelines["agent"].median_cost_usd == pytest.approx(0.015)
    assert report.pipelines["agent"].median_latency_ms == pytest.approx(750.0)


def test_report_header_gates_and_failed_cases(report: Report) -> None:
    assert report.split == "test"
    assert report.test_runs_so_far == 1
    assert report.commit
    assert [(gate.gate, gate.observed, gate.out_of, gate.passed) for gate in report.gates] == [
        ("caught", 1, 2, True),
        ("false_escalations", 1, 2, True),
    ]
    failed = {(f.pipeline, f.repeat, f.case_id, f.grader) for f in report.failed_cases}
    assert ("agent", 2, "c2", "action_match") in failed
    assert ("agent", 1, "c4", "not_escalated") in failed
    assert ("plain", 1, "c1", "conflict_pair_match") in failed
    assert all(f.trace_id for f in report.failed_cases)


def test_files_are_written_and_report_json_round_trips(report: Report, tmp_path: Path) -> None:
    runs_dir = tmp_path / "runs"
    assert Report.model_validate_json((runs_dir / "report.json").read_text()) == report
    assert (runs_dir / "results" / "agent.r2.jsonl").is_file()
    assert (runs_dir / "results" / "plain.r1.jsonl").is_file()
    records = read_results(runs_dir)
    assert [(r.pipeline, r.repeat, r.case_id) for r in records[:5]] == [
        ("agent", 1, "c1"),
        ("agent", 1, "c2"),
        ("agent", 1, "c3"),
        ("agent", 1, "c4"),
        ("agent", 2, "c1"),
    ]
    assert records[0].trace_id == "agent-c1-r1"


def test_markdown_shows_table_medians_gates_commit_and_test_runs(
    report: Report, tmp_path: Path
) -> None:
    markdown = (tmp_path / "runs" / "report.md").read_text()
    assert "| metric | plain r1 | plain r2 | agent r1 | agent r2 |" in markdown
    assert "| caught | 0/2 | 0/2 | 2/2 | 1/2 |" in markdown
    assert "| false escalations | 0/2 | 0/2 | 1/2 | 0/2 |" in markdown
    assert "| correct | 2/2 | 2/2 | 2/2 | 2/2 |" in markdown
    assert "| median cost per ticket (USD) | 0.0075 |  | 0.0150 |  |" in markdown
    assert "| median latency per ticket (ms) | 375 |  | 750 |  |" in markdown
    assert "PASS caught (agent, worst repeat): 1/2, required >= 1" in markdown
    assert "PASS false_escalations (agent, worst repeat): 1/2, required <= 1" in markdown
    assert f"commit: `{report.commit}`" in markdown
    assert "test runs so far: 1" in markdown


def test_failure_review_lists_failed_cases_with_trace_steps(
    report: Report, tmp_path: Path, traces_dir: Path
) -> None:
    reviews = review_failures(tmp_path / "runs", traces_dir)
    assert len(reviews) == len(report.failed_cases)
    review = next(r for r in reviews if (r.pipeline, r.repeat, r.case_id) == ("agent", 2, "c2"))
    assert review.grader == "action_match"
    assert review.trace_file == traces_dir / "agent-c2-r2.jsonl"
    assert [step.split(" [")[0] for step in review.steps] == ["  - retrieve", "  - check"]
    assert "agent r2 c2 action_match" in format_review(review)
    assert str(review.trace_file) in format_review(review)


def test_test_run_is_logged_only_when_asked(
    cases: list[Case],
    metrics: list[Metric],
    fake_factories: Mapping[str, PipelineFactory],
    tmp_path: Path,
    traces_dir: Path,
) -> None:
    setup = setup_for(metrics, [], tmp_path, traces_dir)
    run_eval(fake_factories, cases, setup)
    assert count_test_runs(tmp_path / "runs") == 0
    run_eval(fake_factories, cases, setup, log_test_run=True)
    outcome = run_eval(fake_factories, cases, setup, log_test_run=True)
    assert outcome.report.test_runs_so_far == 2
    assert outcome.exit_code == 0
