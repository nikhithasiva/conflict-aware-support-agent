"""Build `Report` from run records and write report.json and report.md.

Counts are kept per repeat and never averaged or turned into percentages.
"""

import statistics
from collections import defaultdict
from collections.abc import Callable, Sequence
from pathlib import Path

from evalkit.gate import GateSpec, evaluate_gates
from evalkit.metrics import Metric, count_metric
from evalkit.models import (
    Case,
    FailedCase,
    GateResult,
    GradeResult,
    MetricCount,
    PipelineReport,
    RepeatReport,
    Report,
    Split,
)
from evalkit.runner import RunRecord
from evalkit.traces import trace_path, trace_totals

REPORT_JSON = "report.json"
REPORT_MARKDOWN = "report.md"


def build_report(
    records: Sequence[RunRecord],
    cases: Sequence[Case],
    metrics: Sequence[Metric],
    gate_specs: Sequence[GateSpec],
    traces_dir: Path,
    split: Split,
    commit: str,
    test_runs_so_far: int,
) -> Report:
    by_pipeline: dict[str, list[RunRecord]] = defaultdict(list)
    for record in records:
        by_pipeline[record.pipeline].append(record)
    pipelines = {
        name: _pipeline_report(group, cases, metrics, traces_dir)
        for name, group in by_pipeline.items()
    }
    return Report(
        commit=commit,
        split=split,
        test_runs_so_far=test_runs_so_far,
        pipelines=pipelines,
        gates=evaluate_gates(pipelines, gate_specs),
        failed_cases=_failed_cases(records),
    )


def _pipeline_report(
    records: Sequence[RunRecord], cases: Sequence[Case], metrics: Sequence[Metric], traces_dir: Path
) -> PipelineReport:
    by_repeat: dict[int, list[RunRecord]] = defaultdict(list)
    for record in records:
        by_repeat[record.repeat].append(record)
    repeats = [
        _repeat_report(repeat, by_repeat[repeat], cases, metrics) for repeat in sorted(by_repeat)
    ]
    costs, latencies = _per_run_totals(records, traces_dir)
    return PipelineReport(
        repeats=repeats,
        median_cost_usd=_median(costs),
        median_latency_ms=_median(latencies),
    )


def _repeat_report(
    repeat: int, records: Sequence[RunRecord], cases: Sequence[Case], metrics: Sequence[Metric]
) -> RepeatReport:
    grades = {record.case_id: record.grades for record in records}
    totals = {metric.name: count_metric(metric, cases, grades) for metric in metrics}
    tags = sorted({tag for case in cases for tag in case.tags})
    by_tag: dict[str, dict[str, MetricCount]] = {}
    for tag in tags:
        counts = {metric.name: count_metric(metric, cases, grades, tag) for metric in metrics}
        by_tag[tag] = {name: count for name, count in counts.items() if count.total > 0}
    return RepeatReport(repeat=repeat, metrics=totals, by_tag=by_tag)


def _per_run_totals(
    records: Sequence[RunRecord], traces_dir: Path
) -> tuple[list[float], list[float]]:
    costs: list[float] = []
    latencies: list[float] = []
    for record in records:
        if record.trace_id is None:
            costs.append(0.0)
            latencies.append(0.0)
        else:
            cost, latency = trace_totals(trace_path(traces_dir, record.trace_id))
            costs.append(cost)
            latencies.append(latency)
    return costs, latencies


def _median(values: Sequence[float]) -> float:
    return float(statistics.median(values)) if values else 0.0


def _failed_cases(records: Sequence[RunRecord]) -> list[FailedCase]:
    return [
        FailedCase(
            pipeline=record.pipeline,
            repeat=record.repeat,
            case_id=record.case_id,
            grader=grade.grader,
            reason=grade.reason,
            trace_id=record.trace_id,
        )
        for record in records
        for grade in _failed_grades(record.grades)
    ]


def _failed_grades(grades: Sequence[GradeResult]) -> list[GradeResult]:
    return [grade for grade in grades if not grade.passed]


def write_report(report: Report, metrics: Sequence[Metric], output_dir: Path) -> list[Path]:
    """Write report.json and report.md into `output_dir`."""
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / REPORT_JSON
    markdown_path = output_dir / REPORT_MARKDOWN
    json_path.write_text(report.model_dump_json(indent=2) + "\n", encoding="utf-8")
    markdown_path.write_text(render_markdown(report, metrics), encoding="utf-8")
    return [json_path, markdown_path]


def render_markdown(report: Report, metrics: Sequence[Metric]) -> str:
    columns = [
        (name, repeat) for name, pipeline in report.pipelines.items() for repeat in pipeline.repeats
    ]
    header = ["metric", *(f"{name} r{repeat.repeat}" for name, repeat in columns)]
    rows = [_metric_row(metric, columns) for metric in metrics]
    rows.append(
        _median_row("median cost per ticket (USD)", report, lambda p: f"{p.median_cost_usd:.4f}")
    )
    rows.append(
        _median_row(
            "median latency per ticket (ms)", report, lambda p: f"{p.median_latency_ms:.0f}"
        )
    )
    lines = [
        "# Eval report",
        "",
        f"- commit: `{report.commit}`",
        f"- split: {report.split}",
        f"- test runs so far: {report.test_runs_so_far}",
        "",
        _table(header, rows),
        "",
        "## Gates",
        "",
        *_gate_lines(report.gates),
        "",
    ]
    return "\n".join(lines)


def _metric_row(metric: Metric, columns: Sequence[tuple[str, RepeatReport]]) -> list[str]:
    label = metric.label or metric.name
    return [label, *(_count_text(metric, repeat.metrics.get(metric.name)) for _, repeat in columns)]


def _count_text(metric: Metric, count: MetricCount | None) -> str:
    if count is None:
        return "-"
    shown = count.total - count.passed if metric.show_failures else count.passed
    return f"{shown}/{count.total}"


def _median_row(label: str, report: Report, show: Callable[[PipelineReport], str]) -> list[str]:
    cells: list[str] = []
    for pipeline in report.pipelines.values():
        cells.extend([show(pipeline), *[""] * (len(pipeline.repeats) - 1)])
    return [label, *cells]


def _table(header: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    def line(cells: Sequence[str]) -> str:
        return "| " + " | ".join(cells) + " |"

    separator = line(["---"] * len(header))
    return "\n".join([line(header), separator, *(line(row) for row in rows)])


def _gate_lines(gates: Sequence[GateResult]) -> list[str]:
    if not gates:
        return ["No gates defined."]
    return [_gate_line(gate) for gate in gates]


def _gate_line(gate: GateResult) -> str:
    verdict = "PASS" if gate.passed else "FAIL"
    comparison = ">=" if gate.direction == "min" else "<="
    return (
        f"- {verdict} {gate.gate} ({gate.pipeline}, worst repeat): "
        f"{gate.observed}/{gate.out_of}, required {comparison} {gate.threshold}"
    )
