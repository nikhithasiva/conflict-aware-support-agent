from types import SimpleNamespace

from evalkit.runner import RunRecord
from pipeline.action_stats import compute_action_stats, render_action_stats


def record(case_id: str, result: dict[str, object]) -> RunRecord:
    return RunRecord.model_validate(
        {"pipeline": "fake", "repeat": 1, "case_id": case_id, "result": result,
         "trace_id": None, "grades": []}
    )  # fmt: skip


def test_tool_calls_refusals_and_unfinished_scenarios(build: SimpleNamespace) -> None:
    calls = [build.tool_call(), build.tool_call(ok=False), build.tool_call(ok=False)]
    records = [
        record("s-1", build.result(tool_calls=calls)),
        record("s-2", build.result(status="budget_exceeded")),
        record("s-3", {}),
    ]
    [run] = compute_action_stats(records).runs
    assert (run.median_tool_calls, run.max_tool_calls) == (2.0, 3)
    assert run.refused_tool_calls == 2
    assert run.refused_by_error_code == {"out_of_scope": 2}
    assert [(item.scenario_id, item.status) for item in run.not_completed] == [
        ("s-2", "budget_exceeded"),
        ("s-3", "raised"),
    ]
    assert "out_of_scope 2" in render_action_stats(compute_action_stats(records))
