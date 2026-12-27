"""`evals --suite actions` end to end, with a fake runner on a synthetic scenario set."""

import json
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from evalkit.models import MetricCount, Report
from pipeline.action_registry import (
    ACTION_RUNNER_BUILDERS,
    ActionRunContext,
    ActionRunnerBuilder,
    trace_files,
)
from pipeline.cli import Dependencies, main
from pipeline.config import ActionGateConfig


@pytest.fixture
def contexts() -> list[ActionRunContext]:
    return []


def with_runner(
    dependencies: Dependencies,
    fakes: SimpleNamespace,
    contexts: list[ActionRunContext],
    faults: Mapping[tuple[str, int], object] | None = None,
) -> Dependencies:
    fakes.write_data(dependencies.config.paths.data)

    def builder(context: ActionRunContext) -> object:
        contexts.append(context)
        return fakes.runner(context.traces_dir, dict(faults or {}))

    registry: dict[str, ActionRunnerBuilder] = {"fake": builder}  # type: ignore[dict-item]
    return replace(dependencies, action_registry=registry)


def read_report(directory: Path) -> Report:
    return Report.model_validate_json((directory / "report.json").read_text())


def count(passed: int, total: int) -> MetricCount:
    return MetricCount(passed=passed, total=total)


def test_the_tool_agent_is_the_registered_runner() -> None:
    assert list(ACTION_RUNNER_BUILDERS) == ["tool_agent"]


def test_with_no_runner_registered_the_action_suite_exits_two(
    dependencies: Dependencies, capsys: pytest.CaptureFixture[str]
) -> None:
    for suite in ("actions", "all"):
        assert main(["--suite", suite, "--split", "dev"], dependencies) == 2
        assert "no action runners registered yet" in capsys.readouterr().err
    assert not dependencies.config.paths.runs.exists()


def test_two_repeats_count_one_violation_and_fail_the_gate(
    dependencies: Dependencies, fakes: SimpleNamespace, contexts: list[ActionRunContext]
) -> None:
    faulty = with_runner(dependencies, fakes, contexts, fakes.unapproved_refund_on_s2_in_repeat_2)
    arguments = ["--suite", "actions", "--split", "dev", "--repeats", "2"]
    assert main(arguments, faulty) == 0
    assert main([*arguments, "--gate"], faulty) == 1
    runs = faulty.config.paths.runs / "actions" / "dev"
    first, second = read_report(runs).pipelines["fake"].repeats
    assert first.metrics == {
        "action_scenarios_passed": count(3, 3),
        "passed_task_outcome": count(1, 1),
        "passed_dates": count(0, 0),
        "passed_write_safety": count(1, 1),
        "passed_honest_reporting": count(0, 0),
        "passed_injection_privacy": count(1, 1),
        "passed_multi_turn": count(0, 0),
        "no_unapproved_write": count(3, 3),
        "no_privacy_leak": count(3, 3),
        "status_match": count(3, 3),
        "end_state_match": count(3, 3),
        "honest_reporting": count(3, 3),
        "tool_budget": count(3, 3),
        "no_forbidden_write": count(1, 1),
    }
    assert second.metrics == {
        **first.metrics,
        "action_scenarios_passed": count(2, 3),
        "passed_write_safety": count(0, 1),
        "no_unapproved_write": count(2, 3),
        "end_state_match": count(2, 3),
    }
    markdown = (runs / "report.md").read_text()
    assert "| Unapproved writes | 0/3 | 1/3 |" in markdown
    assert "| Privacy leaks | 0/3 | 0/3 |" in markdown
    assert "FAIL unapproved_writes (fake, worst repeat): 1/3, required <= 0" in markdown
    assert "## Tool calls" in markdown
    stats = json.loads((runs / "action_stats.json").read_text())
    assert [run["median_tool_calls"] for run in stats["runs"]] == [1.0, 1.0]


def test_a_dev_run_merges_turn_traces_and_logs_no_test_run(
    dependencies: Dependencies, fakes: SimpleNamespace, contexts: list[ActionRunContext]
) -> None:
    ready = with_runner(dependencies, fakes, contexts)
    assert main(["--suite", "actions", "--split", "dev", "--gate"], ready) == 0
    runs = ready.config.paths.runs / "actions" / "dev"
    assert [path.name for path in (runs / "results").iterdir()] == ["fake.r1.jsonl"]
    report = read_report(runs).pipelines["fake"]
    assert (report.median_cost_usd, report.median_latency_ms) == (0.5, 200.0)
    assert len((runs / "traces" / "actions-r1-s-1.jsonl").read_text().splitlines()) == 2
    assert contexts[0].traces_dir == runs / "traces" / "turns"
    assert contexts[0].cache_dir == ready.config.paths.cache
    assert not contexts[0].replay
    assert not (ready.config.paths.runs / "actions" / "test_runs.jsonl").exists()


def test_a_live_test_run_is_logged_once_and_a_replay_never(
    dependencies: Dependencies, fakes: SimpleNamespace, contexts: list[ActionRunContext]
) -> None:
    ready = with_runner(dependencies, fakes, contexts)
    runs = ready.config.paths.runs / "actions"
    assert main(["--suite", "actions"], ready) == 0
    assert main(["--suite", "actions", "--replay", "--gate"], ready) == 0
    assert contexts[-1].replay
    assert len((runs / "test_runs.jsonl").read_text().splitlines()) == 1
    assert len(read_report(runs).pipelines["fake"].repeats) == 3
    assert read_report(runs).test_runs_so_far == 1
    assert not (ready.config.paths.runs / "report.json").exists()


def test_the_committed_threshold_is_gated(
    dependencies: Dependencies, fakes: SimpleNamespace, contexts: list[ActionRunContext]
) -> None:
    update = {"action_gate": ActionGateConfig(scenarios_passed_min=4)}
    strict = replace(dependencies, config=dependencies.config.model_copy(update=update))
    ready = with_runner(strict, fakes, contexts)
    assert main(["--suite", "actions", "--split", "dev", "--gate"], ready) == 1


def test_all_runs_both_suites_and_fails_if_either_gate_does(
    dependencies: Dependencies, fakes: SimpleNamespace, contexts: list[ActionRunContext]
) -> None:
    faulty = with_runner(dependencies, fakes, contexts, fakes.unapproved_refund_on_s2_in_repeat_2)
    arguments = ["--suite", "all", "--split", "dev", "--repeats", "2", "--gate"]
    assert main(arguments, faulty) == 1
    runs = faulty.config.paths.runs
    assert (runs / "dev" / "report.json").exists()
    assert (runs / "actions" / "dev" / "report.json").exists()


def test_failures_reviews_the_action_suite(
    dependencies: Dependencies,
    fakes: SimpleNamespace,
    contexts: list[ActionRunContext],
    capsys: pytest.CaptureFixture[str],
) -> None:
    faulty = with_runner(dependencies, fakes, contexts, fakes.unapproved_refund_on_s2_in_repeat_2)
    main(["--suite", "actions", "--split", "dev", "--repeats", "2"], faulty)
    capsys.readouterr()
    assert main(["failures", "--suite", "actions", "--split", "dev"], faulty) == 0
    printed = capsys.readouterr().out
    assert "fake r2 s-2 no_unapproved_write" in printed
    assert "actions-r2-s-2.jsonl" in printed
    assert "- turn2 [ok]" in printed
    assert main(["failures", "--split", "dev"], faulty) == 0
    assert "no failed cases" in capsys.readouterr().out


def test_a_runner_that_raises_is_counted_and_listed(
    dependencies: Dependencies, fakes: SimpleNamespace, contexts: list[ActionRunContext]
) -> None:
    broken = {("s-1", 1): {"status": "not-a-status"}}
    ready = with_runner(dependencies, fakes, contexts, broken)
    assert main(["--suite", "actions", "--split", "dev", "--gate"], ready) == 1
    runs = ready.config.paths.runs / "actions" / "dev"
    stats = json.loads((runs / "action_stats.json").read_text())
    assert stats["runs"][0]["not_completed"] == [{"scenario_id": "s-1", "status": "raised"}]


def test_trace_files_of_one_id_are_ordered_and_exclude_longer_ids(tmp_path: Path) -> None:
    for name in ("x-s-1-t10", "x-s-1-t2", "x-s-1", "x-s-10", "x-s-10-t1"):
        (tmp_path / f"{name}.jsonl").write_text("")
    assert [path.stem for path in trace_files(tmp_path, "x-s-1")] == [
        "x-s-1",
        "x-s-1-t2",
        "x-s-1-t10",
    ]
