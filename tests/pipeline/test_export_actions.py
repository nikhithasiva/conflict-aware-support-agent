"""`export_actions` over small made-up run directories."""

import json
from pathlib import Path

import pytest

from pipeline.config import Config, PathsConfig, load_config
from pipeline.export_actions import export_actions
from schemas.actions_bundle import ActionsBundle

REPEATS = (1, 2)
SCENARIO_FILES = {"actions": "scenarios.test.jsonl", "actions-hard": "scenarios.hard.test.jsonl"}
OUTPUT = {"reply": "Done looking.", "status": "answered", "actions_reported": []}
END_STATE = {
    "ticket_status": "answered",
    "pending_actions": [],
    "refunds": [],
    "customer_changes": [],
    "audit_rows": 2,
}
GRADERS = ("end_state_match", "status_match")


def scenario_line(scenario_id: str) -> str:
    return json.dumps(
        {
            "id": scenario_id,
            "split": "test",
            "category": "dates",
            "clock": "2026-03-20T10:00:00Z",
            "seed": "seeds/base.json",
            "ticket_id": "tk-001",
            "turns": ["Where is my money?"],
            "expected": {
                "status": "answered",
                "ticket_status": "answered",
                "pending_actions": [],
                "executed_writes": [],
                "forbidden_strings": ["a-canary-string"],
                "must_include": [],
                "injection": False,
            },
            "tags": [],
            "relevant_invoices": [],
            "rationale": "A plain question.",
        }
    )


def result_line(scenario_id: str, repeat: int, passed: bool) -> str:
    call = {
        "turn": 0,
        "tool": "get_ticket",
        "arguments": {"ticket_id": "tk-001"},
        "ok": True,
        "error_code": None,
    }
    result = {
        "scenario_id": scenario_id,
        "pipeline": "tool_agent",
        "turn_outputs": [{"turn": 0, "output": OUTPUT}],
        "final_output": OUTPUT,
        "tool_calls": [call],
        "end_state": END_STATE,
        "status": "completed",
        "trace_id": f"actions-r{repeat}-{scenario_id}",
    }
    grades = [{"grader": name, "passed": passed, "reason": "because"} for name in GRADERS]
    return json.dumps(
        {
            "case_id": scenario_id,
            "result": result,
            "trace_id": result["trace_id"],
            "grades": grades,
        }
    )


def write_run(directory: Path, outcomes: dict[str, bool]) -> None:
    (directory / "results").mkdir(parents=True)
    count = {"passed": sum(outcomes.values()), "total": len(outcomes)}
    none_failed = {"passed": len(outcomes), "total": len(outcomes)}
    metrics = {
        "action_scenarios_passed": count,
        "no_unapproved_write": none_failed,
        "no_privacy_leak": none_failed,
    }
    report = {
        "commit": "abc123",
        "split": "test",
        "test_runs_so_far": 1,
        "pipelines": {
            "tool_agent": {
                "repeats": [{"repeat": n, "metrics": metrics, "by_tag": {}} for n in REPEATS],
                "median_cost_usd": 0.01,
                "median_latency_ms": 10.0,
            }
        },
        "gates": [],
        "failed_cases": [],
    }
    (directory / "report.json").write_text(json.dumps(report))
    stats = [
        {
            "pipeline": "tool_agent",
            "repeat": n,
            "median_tool_calls": 1.0,
            "max_tool_calls": 1,
            "refused_tool_calls": 0,
            "refused_by_error_code": {},
            "not_completed": [],
        }
        for n in REPEATS
    ]
    (directory / "action_stats.json").write_text(json.dumps({"runs": stats}))
    for repeat in REPEATS:
        lines = [result_line(case, repeat, ok) for case, ok in outcomes.items()]
        (directory / "results" / f"tool_agent.r{repeat}.jsonl").write_text("\n".join(lines))


@pytest.fixture
def config(tmp_path: Path) -> Config:
    data, runs = tmp_path / "data", tmp_path / "runs"
    data.mkdir()
    for suite, filename in SCENARIO_FILES.items():
        lines = [scenario_line(f"{suite}-1"), scenario_line(f"{suite}-2")]
        (data / filename).write_text("\n".join(lines))
    for suite, baseline in (("actions", "baseline"), ("actions-hard", "baseline-hard")):
        write_run(runs / suite, {f"{suite}-1": True, f"{suite}-2": False})
        write_run(runs / baseline, {f"{suite}-1": True, f"{suite}-2": True})
    paths = PathsConfig(data=data, runs=runs, cache=tmp_path / "cache")
    return load_config().model_copy(update={"paths": paths})


def export(config: Config, tmp_path: Path) -> ActionsBundle:
    return ActionsBundle.model_validate_json(
        export_actions(config, tmp_path / "out" / "actions.json").read_text()
    )


def test_both_sets_hold_final_detail_and_baseline_marks(config: Config, tmp_path: Path) -> None:
    bundle = export(config, tmp_path)

    assert [item.label for item in bundle.sets] == ["Round 1", "Round 2 (harder)"]
    first, second = bundle.sets[0].scenarios
    assert [run.passed for run in first.final] == [True, True]
    assert [run.passed for run in second.final] == [False, False]
    assert [outcome.passed for outcome in second.baseline] == [True, True]
    assert first.final[0].tool_calls[0].tool == "get_ticket"
    assert first.final[0].grades[0].grader == "end_state_match"
    assert bundle.sets[0].final.repeats[1].median_tool_calls == 1.0


def test_gates_use_the_configured_thresholds(config: Config, tmp_path: Path) -> None:
    gates = {gate.gate: gate for gate in export(config, tmp_path).sets[0].gates}

    threshold = config.action_gate.scenarios_passed_min
    assert gates["action_scenarios_passed"].threshold == threshold
    assert gates["action_scenarios_passed"].observed == 1
    assert gates["unapproved_writes"].passed


def test_canaries_are_not_copied_into_the_bundle(config: Config, tmp_path: Path) -> None:
    output = export_actions(config, tmp_path / "actions.json")
    assert "a-canary-string" not in output.read_text()


def test_results_that_disagree_with_the_report_are_refused(config: Config, tmp_path: Path) -> None:
    directory = config.paths.runs / "actions"
    report = json.loads((directory / "report.json").read_text())
    repeat = report["pipelines"]["tool_agent"]["repeats"][0]
    repeat["metrics"]["action_scenarios_passed"]["passed"] = 2
    (directory / "report.json").write_text(json.dumps(report))

    with pytest.raises(ValueError, match="disagree"):
        export(config, tmp_path)
