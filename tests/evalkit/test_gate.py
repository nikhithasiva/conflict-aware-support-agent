import pytest

from evalkit.gate import GateSpec, evaluate_gates, gate_exit_code
from evalkit.models import MetricCount, PipelineReport, RepeatReport


def pipeline_with(passed_per_repeat: list[int], total: int = 10) -> dict[str, PipelineReport]:
    repeats = [
        RepeatReport(
            repeat=number,
            metrics={"caught": MetricCount(passed=passed, total=total)},
            by_tag={},
        )
        for number, passed in enumerate(passed_per_repeat, start=1)
    ]
    return {"agent": PipelineReport(repeats=repeats, median_cost_usd=0.0, median_latency_ms=0.0)}


MIN_8 = GateSpec("caught", "agent", "caught", "min", 8)
MAX_3_INVERTED = GateSpec("false", "agent", "caught", "max", 3, invert=True)


def test_min_gate_passes_exactly_at_the_threshold() -> None:
    gates = evaluate_gates(pipeline_with([8, 9, 10]), [MIN_8])
    assert gates[0].passed
    assert (gates[0].observed, gates[0].out_of) == (8, 10)
    assert gate_exit_code(gates) == 0


def test_min_gate_fails_below_the_threshold_and_exits_non_zero() -> None:
    gates = evaluate_gates(pipeline_with([7, 9, 10]), [MIN_8])
    assert not gates[0].passed
    assert gate_exit_code(gates) == 1


def test_worst_repeat_decides_for_min_gates() -> None:
    gates = evaluate_gates(pipeline_with([10, 10, 7]), [MIN_8])
    assert gates[0].observed == 7
    assert not gates[0].passed


def test_inverted_max_gate_counts_failures_on_the_worst_repeat() -> None:
    passing = evaluate_gates(pipeline_with([7, 9]), [MAX_3_INVERTED])
    assert (passing[0].observed, passing[0].passed) == (3, True)
    failing = evaluate_gates(pipeline_with([9, 6]), [MAX_3_INVERTED])
    assert (failing[0].observed, failing[0].passed) == (4, False)
    assert gate_exit_code(failing) == 1


def test_one_failing_gate_fails_the_exit_code() -> None:
    gates = evaluate_gates(
        pipeline_with([9]), [MIN_8, GateSpec("strict", "agent", "caught", "min", 10)]
    )
    assert [gate.passed for gate in gates] == [True, False]
    assert gate_exit_code(gates) == 1


def test_unknown_pipeline_or_metric_is_an_error() -> None:
    with pytest.raises(ValueError, match="was not run"):
        evaluate_gates(pipeline_with([9]), [GateSpec("x", "plain", "caught", "min", 1)])
    with pytest.raises(ValueError, match="not in the report"):
        evaluate_gates(pipeline_with([9]), [GateSpec("x", "agent", "other", "min", 1)])
