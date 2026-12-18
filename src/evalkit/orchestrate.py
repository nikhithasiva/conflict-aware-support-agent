"""`run_eval`: runner, results files, report and gate in one call."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from evalkit.gate import GateSpec, gate_exit_code
from evalkit.metrics import Metric
from evalkit.models import Case, Report, Split
from evalkit.report import build_report, write_report
from evalkit.results import write_results
from evalkit.runner import PipelineFactory, RunRecord, run_pipelines
from evalkit.testruns import append_test_run, count_test_runs, current_commit


@dataclass(frozen=True)
class EvalSetup:
    """Everything `run_eval` needs besides the pipelines and the cases."""

    metrics: Sequence[Metric]
    gates: Sequence[GateSpec]
    runs_dir: Path
    traces_dir: Path
    split: Split
    repeats: int = 1
    concurrency: int = 4


@dataclass(frozen=True)
class EvalOutcome:
    report: Report
    records: list[RunRecord]
    exit_code: int


def run_eval(
    factories: Mapping[str, PipelineFactory],
    cases: Sequence[Case],
    setup: EvalSetup,
    log_test_run: bool = False,
) -> EvalOutcome:
    """Run, store results under `runs_dir/results`, write report.json and report.md to
    `runs_dir`, and evaluate the gates.

    Pass `log_test_run=True` for live test-split runs (not replays); the entry is logged before
    the report is built so `test_runs_so_far` includes this run. `exit_code` is non-zero when a
    gate failed.
    """
    commit = current_commit()
    records = run_pipelines(factories, cases, setup.metrics, setup.repeats, setup.concurrency)
    write_results(records, setup.runs_dir)
    if log_test_run:
        append_test_run(setup.runs_dir, setup.split, setup.repeats, list(factories), commit)
    report = build_report(
        records,
        cases,
        setup.metrics,
        setup.gates,
        setup.traces_dir,
        setup.split,
        commit.label,
        count_test_runs(setup.runs_dir),
    )
    write_report(report, setup.metrics, setup.runs_dir)
    return EvalOutcome(report=report, records=records, exit_code=gate_exit_code(report.gates))
