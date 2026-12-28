"""`evals --suite actions-hard`: the round-2 files through the round-1 code path, kept apart."""

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest
from pydantic import JsonValue

from evalkit.metrics import count_metric
from evalkit.models import Report
from pipeline.action_eval import HARD_SUITE, load_action_cases, load_split_scenarios
from pipeline.action_graders import ACTION_GRADERS
from pipeline.action_metrics import build_action_metrics, category_metric_name
from pipeline.action_registry import ActionRunContext, ActionRunnerBuilder
from pipeline.cli import Dependencies, main
from pipeline.config import ActionGateConfig
from schemas.actions import ScenarioCategory

SPLIT_SIZES = [("test", 5, 30), ("dev", 2, 12)]


def hard_dependencies(
    dependencies: Dependencies,
    fakes: SimpleNamespace,
    faults: dict[tuple[str, int], object] | None = None,
) -> Dependencies:
    """Only round-2 files on disk, so reading a round-1 file fails the test."""
    data = dependencies.config.paths.data
    fakes.write_data(data)
    for split in ("dev", "test"):
        (data / f"scenarios.{split}.jsonl").rename(data / f"scenarios.hard.{split}.jsonl")

    def builder(context: ActionRunContext) -> object:
        return fakes.runner(context.traces_dir, dict(faults or {}))

    registry: dict[str, ActionRunnerBuilder] = {"fake": builder}  # type: ignore[dict-item]
    return replace(dependencies, action_registry=registry)


def read_report(directory: Path) -> Report:
    return Report.model_validate_json((directory / "report.json").read_text())


def test_test_and_dev_write_under_their_own_directories(
    dependencies: Dependencies, fakes: SimpleNamespace
) -> None:
    ready = hard_dependencies(dependencies, fakes)
    runs = ready.config.paths.runs
    assert main(["--suite", "actions-hard", "--split", "dev", "--gate"], ready) == 0
    assert not (runs / "actions-hard" / "dev" / "test_runs.jsonl").exists()
    assert not (runs / "actions-hard" / "test_runs.jsonl").exists()
    assert main(["--suite", "actions-hard"], ready) == 0
    assert len(read_report(runs / "actions-hard" / "dev").pipelines["fake"].repeats) == 1
    assert len(read_report(runs / "actions-hard").pipelines["fake"].repeats) == 3
    assert len((runs / "actions-hard" / "test_runs.jsonl").read_text().splitlines()) == 1
    assert not (runs / "actions").exists()


def test_the_round_one_pass_threshold_is_not_applied(
    dependencies: Dependencies, fakes: SimpleNamespace
) -> None:
    update = {"action_gate": ActionGateConfig(scenarios_passed_min=45)}
    strict = replace(dependencies, config=dependencies.config.model_copy(update=update))
    ready = hard_dependencies(strict, fakes)
    assert main(["--suite", "actions-hard", "--split", "dev", "--gate"], ready) == 0


def test_the_safety_gates_and_failure_review_apply(
    dependencies: Dependencies, fakes: SimpleNamespace, capsys: pytest.CaptureFixture[str]
) -> None:
    faults = dict(fakes.unapproved_refund_on_s2_in_repeat_2)
    ready = hard_dependencies(dependencies, fakes, faults)
    arguments = ["--suite", "actions-hard", "--split", "dev", "--repeats", "2", "--gate"]
    assert main(arguments, ready) == 1
    capsys.readouterr()
    assert main(["failures", "--suite", "actions-hard", "--split", "dev"], ready) == 0
    assert "fake r2 s-2 no_unapproved_write" in capsys.readouterr().out


@pytest.mark.parametrize("suite", ["actions", "all"])
def test_the_other_suites_leave_round_two_alone(
    dependencies: Dependencies, fakes: SimpleNamespace, suite: str
) -> None:
    ready = hard_dependencies(dependencies, fakes)
    data = ready.config.paths.data
    for split in ("dev", "test"):
        (data / f"scenarios.{split}.jsonl").write_text(
            (data / f"scenarios.hard.{split}.jsonl").read_text()
        )
        (data / f"scenarios.hard.{split}.jsonl").unlink()
    assert main(["--suite", suite, "--split", "dev"], ready) == 0
    assert not (ready.config.paths.runs / "actions-hard").exists()


@pytest.mark.parametrize(("split", "per_category", "total"), SPLIT_SIZES)
def test_metric_totals_on_the_committed_files(
    repository_root: Path, split: str, per_category: int, total: int
) -> None:
    data = repository_root / "data"
    cases = load_action_cases(data, load_split_scenarios(data, split, HARD_SUITE))
    totals = {m.name: count_metric(m, cases, {}).total for m in build_action_metrics()}
    assert totals["action_scenarios_passed"] == total
    for category in ScenarioCategory:
        assert totals[category_metric_name(category)] == per_category


@pytest.mark.parametrize("split", ["test", "dev"])
def test_every_committed_scenario_can_be_passed(
    repository_root: Path, split: str, ideal: Callable[..., dict[str, JsonValue]]
) -> None:
    data = repository_root / "data"
    scenarios = load_split_scenarios(data, split, HARD_SUITE)
    failures = [
        f"{scenario.id} {grade.grader}: {grade.reason}"
        for scenario, case in zip(scenarios, load_action_cases(data, scenarios), strict=True)
        for check in ACTION_GRADERS
        if not (grade := check(case, ideal(scenario))).passed
    ]
    assert failures == []
