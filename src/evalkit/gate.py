"""Gates: thresholds on a metric, judged on the worst repeat of one pipeline."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from evalkit.models import GateDirection, GateResult, MetricCount, PipelineReport


@dataclass(frozen=True)
class GateSpec:
    """One threshold. With `invert`, the observed value is total - passed."""

    name: str
    pipeline: str
    metric: str
    direction: GateDirection
    threshold: int
    invert: bool = False


def evaluate_gates(
    pipelines: Mapping[str, PipelineReport], specs: Sequence[GateSpec]
) -> list[GateResult]:
    return [_evaluate(pipelines, spec) for spec in specs]


def gate_exit_code(gates: Sequence[GateResult]) -> int:
    """0 when every gate passed, 1 otherwise."""
    return 0 if all(gate.passed for gate in gates) else 1


def _evaluate(pipelines: Mapping[str, PipelineReport], spec: GateSpec) -> GateResult:
    if spec.pipeline not in pipelines:
        raise ValueError(f"gate {spec.name!r}: pipeline {spec.pipeline!r} was not run")
    counts = [_count(repeat.metrics, spec) for repeat in pipelines[spec.pipeline].repeats]
    if not counts:
        raise ValueError(f"gate {spec.name!r}: pipeline {spec.pipeline!r} has no repeats")
    observed_counts = [(_observed(count, spec), count.total) for count in counts]
    pick_worst = min if spec.direction == "min" else max
    observed, out_of = pick_worst(observed_counts, key=lambda pair: pair[0])
    met = observed >= spec.threshold if spec.direction == "min" else observed <= spec.threshold
    return GateResult(
        gate=spec.name,
        pipeline=spec.pipeline,
        direction=spec.direction,
        threshold=spec.threshold,
        observed=observed,
        out_of=out_of,
        passed=met,
    )


def _count(metrics: Mapping[str, MetricCount], spec: GateSpec) -> MetricCount:
    if spec.metric not in metrics:
        raise ValueError(f"gate {spec.name!r}: metric {spec.metric!r} is not in the report")
    return metrics[spec.metric]


def _observed(count: MetricCount, spec: GateSpec) -> int:
    return count.total - count.passed if spec.invert else count.passed
