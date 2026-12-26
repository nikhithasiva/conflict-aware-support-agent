import json
from dataclasses import replace
from pathlib import Path

import pytest

from evalkit.models import Report
from pipeline.cli import Dependencies, main
from pipeline.config import GateConfig


def read_report(directory: Path) -> Report:
    return Report.model_validate_json((directory / "report.json").read_text())


def result_files(directory: Path) -> list[str]:
    return sorted(path.name for path in (directory / "results").glob("*.jsonl"))


def test_an_empty_registry_exits_two_and_touches_nothing(
    dependencies: Dependencies, capsys: pytest.CaptureFixture[str]
) -> None:
    empty = replace(dependencies, registry={})
    assert main(["--split", "dev"], empty) == 2
    assert "no pipelines registered yet" in capsys.readouterr().err
    assert not empty.config.paths.runs.exists()
    assert not empty.config.paths.cache.exists()


def test_a_dev_run_writes_under_runs_dev_with_one_repeat_and_logs_no_test_run(
    dependencies: Dependencies,
) -> None:
    assert main(["--split", "dev"], dependencies) == 0
    runs = dependencies.config.paths.runs
    assert result_files(runs / "dev") == ["agent.r1.jsonl"]
    assert read_report(runs / "dev").split == "dev"
    assert (runs / "dev" / "traces" / "agent-r1-d-1.jsonl").exists()
    assert not (runs / "report.json").exists()
    assert not (runs / "test_runs.jsonl").exists()


def test_a_live_test_run_has_three_repeats_logs_one_test_run_and_keeps_dev_separate(
    dependencies: Dependencies,
) -> None:
    runs = dependencies.config.paths.runs
    main(["--split", "dev"], dependencies)
    dev_report = (runs / "dev" / "report.json").read_text()
    assert main(["--split", "test"], dependencies) == 0
    assert result_files(runs) == ["agent.r1.jsonl", "agent.r2.jsonl", "agent.r3.jsonl"]
    assert (runs / "traces" / "agent-r3-t-4.jsonl").exists()
    assert read_report(runs).test_runs_so_far == 1
    assert len((runs / "test_runs.jsonl").read_text().splitlines()) == 1
    assert (runs / "dev" / "report.json").read_text() == dev_report


def test_the_second_run_in_replay_mode_makes_no_real_calls_and_logs_no_test_run(
    dependencies: Dependencies, embed_calls: list[list[str]], model_calls: list[str]
) -> None:
    assert main(["--split", "test"], dependencies) == 0
    runs = dependencies.config.paths.runs
    first_report = read_report(runs)
    assert model_calls and embed_calls
    embed_calls.clear()
    model_calls.clear()

    assert main(["--split", "test", "--replay"], dependencies) == 0

    assert embed_calls == []
    assert model_calls == []
    assert len((runs / "test_runs.jsonl").read_text().splitlines()) == 1
    replayed = read_report(runs)
    assert replayed.pipelines["agent"].repeats == first_report.pipelines["agent"].repeats


def test_replay_without_a_recorded_run_fails_each_ticket_clearly(
    dependencies: Dependencies, embed_calls: list[list[str]]
) -> None:
    assert main(["--split", "dev", "--replay"], dependencies) == 0
    assert embed_calls == []
    trace = dependencies.config.paths.runs / "dev" / "traces" / "agent-r1-d-1.jsonl"
    event = json.loads(trace.read_text().splitlines()[0])
    assert event["status"] == "replay_miss"


def test_the_exit_code_is_the_gates_only_when_gate_is_given(dependencies: Dependencies) -> None:
    gate = GateConfig(contradictions_caught_min=2, false_escalations_max=0)
    strict = dependencies.config.model_copy(update={"gate": gate})
    failing = replace(dependencies, config=strict)
    assert main(["--split", "test"], failing) == 0
    assert main(["--split", "test", "--gate"], failing) == 1
    assert main(["--split", "test", "--replay", "--gate"], failing) == 1
    assert main(["--split", "test", "--gate"], dependencies) == 0


def test_repeats_can_be_overridden(dependencies: Dependencies) -> None:
    assert main(["--split", "dev", "--repeats", "2"], dependencies) == 0
    assert result_files(dependencies.config.paths.runs / "dev") == [
        "agent.r1.jsonl",
        "agent.r2.jsonl",
    ]


def test_failures_prints_each_failed_case_with_its_trace(
    dependencies: Dependencies, capsys: pytest.CaptureFixture[str]
) -> None:
    main(["--split", "test", "--repeats", "1"], dependencies)
    capsys.readouterr()
    assert main(["failures"], dependencies) == 0
    printed = capsys.readouterr().out
    assert "agent r1 t-2 citation_expected" in printed
    assert "agent-r1-t-2.jsonl" in printed
    assert "- retrieve [ok]" in printed


def test_failures_without_a_run_says_so(
    dependencies: Dependencies, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["failures", "--split", "dev"], dependencies) == 0
    assert "no failed cases" in capsys.readouterr().out


def test_the_retrieval_diagnostic_refuses_the_test_split(
    dependencies: Dependencies, capsys: pytest.CaptureFixture[str], embed_calls: list[list[str]]
) -> None:
    assert main(["retrieval", "--split", "test"], dependencies) == 2
    assert "dev split only" in capsys.readouterr().err
    assert embed_calls == []


def test_the_retrieval_diagnostic_reports_each_dev_ticket(
    dependencies: Dependencies, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["retrieval"], dependencies) == 0
    printed = capsys.readouterr().out
    assert "d-1 [conflict] both sides" in printed
    assert "d-2 [clean] an expected article" in printed
    assert "t-1" not in printed
    assert "conflict tickets with both sides retrieved: 1/1" in printed
    assert "conflict tickets with both quoted sentences retrieved: 1/1" in printed


def test_the_strategy_comparison_replays_from_the_cache_and_refuses_the_test_split(
    dependencies: Dependencies, capsys: pytest.CaptureFixture[str], embed_calls: list[list[str]]
) -> None:
    assert main(["retrieval", "--compare", "--split", "test"], dependencies) == 2
    assert embed_calls == []
    assert main(["retrieval", "--compare"], dependencies) == 0
    first = capsys.readouterr().out
    embed_calls.clear()
    assert main(["--replay", "retrieval", "--compare"], dependencies) == 0
    assert capsys.readouterr().out == first
    assert embed_calls == []
    assert "| sentence_window | 6 |" in first
    assert "| baseline (spec deviation) | 10 |" in first
    assert "selected by the rule: baseline" in first
