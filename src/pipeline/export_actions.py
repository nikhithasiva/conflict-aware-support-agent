"""Builds `web/public/data/actions.json` from the committed action runs.

It only reads: grades come from the stored result lines and counts from the stored reports, so
nothing is scored again. The gates are the ones CI applies, evaluated on the stored final counts,
because the committed reports were written before the thresholds were set.
"""

import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from evalkit.gate import evaluate_gates
from evalkit.models import GateResult, Report
from evalkit.results import read_results
from evalkit.runner import RunRecord
from pipeline.action_eval import ACTIONS_SUITE, HARD_SUITE, ActionSuite, load_split_scenarios
from pipeline.action_metrics import SCENARIOS_PASSED, build_action_gates
from pipeline.action_stats import STATS_JSON, ActionStats
from pipeline.config import REPOSITORY_ROOT, Config
from schemas.actions import ActionRunResult, Scenario
from schemas.actions_bundle import (
    ActionsBundle,
    ActionScenario,
    RepeatOutcome,
    ScenarioExpectation,
    ScenarioRun,
    ScenarioSet,
    VariantRepeat,
    VariantSummary,
)

DEFAULT_ACTIONS_PATH = REPOSITORY_ROOT / "web" / "public" / "data" / "actions.json"
ACTION_PIPELINE = "tool_agent"


@dataclass(frozen=True)
class SetSource:
    """Where one scenario set's runs are, under `config.paths.runs`."""

    id: str
    label: str
    suite: ActionSuite
    final: str
    baseline: str


SET_SOURCES = (
    SetSource("round1", "Round 1", ACTIONS_SUITE, "actions", "baseline"),
    SetSource("round2", "Round 2 (harder)", HARD_SUITE, "actions-hard", "baseline-hard"),
)

Records = dict[tuple[str, int], RunRecord]
"""(scenario id, repeat) -> the stored line."""


def _report(runs_dir: Path) -> Report:
    report = Report.model_validate_json((runs_dir / "report.json").read_text(encoding="utf-8"))
    if report.split != "test":
        raise ValueError(f"{runs_dir} holds a {report.split} report, not test")
    return report


def _records(runs_dir: Path) -> Records:
    return {
        (record.case_id, record.repeat): record
        for record in read_results(runs_dir)
        if record.pipeline == ACTION_PIPELINE
    }


def _passed(record: RunRecord) -> bool:
    return bool(record.grades) and all(grade.passed for grade in record.grades)


def _variant(runs_dir: Path, records: Records) -> VariantSummary:
    report = _report(runs_dir)
    stats = ActionStats.model_validate_json((runs_dir / STATS_JSON).read_text(encoding="utf-8"))
    by_repeat = {run.repeat: run for run in stats.runs if run.pipeline == ACTION_PIPELINE}
    repeats = []
    for counted in report.pipelines[ACTION_PIPELINE].repeats:
        passed = sum(
            _passed(record) for (_, repeat), record in records.items() if repeat == counted.repeat
        )
        if passed != counted.metrics[SCENARIOS_PASSED].passed:
            raise ValueError(f"{runs_dir}: results and report disagree on run {counted.repeat}")
        run = by_repeat[counted.repeat]
        repeats.append(
            VariantRepeat(
                repeat=counted.repeat,
                metrics=counted.metrics,
                median_tool_calls=run.median_tool_calls,
                refused_tool_calls=run.refused_tool_calls,
                refused_by_error_code=run.refused_by_error_code,
            )
        )
    return VariantSummary(commit=report.commit, repeats=repeats)


def _gates(config: Config, source: SetSource, final_dir: Path) -> list[GateResult]:
    gate = config.action_gate
    minimum = (
        gate.scenarios_passed_min
        if source.suite.has_pass_threshold
        else gate.hard_scenarios_passed_min
    )
    return evaluate_gates(
        _report(final_dir).pipelines, build_action_gates(minimum, [ACTION_PIPELINE])
    )


def _record(records: Records, scenario_id: str, repeat: int) -> RunRecord:
    record = records.get((scenario_id, repeat))
    if record is None or record.trace_id is None:
        raise ValueError(f"{scenario_id} run {repeat} has no stored result")
    return record


def _scenario_run(record: RunRecord) -> ScenarioRun:
    result = ActionRunResult.model_validate_json(json.dumps(record.result))
    return ScenarioRun(
        repeat=record.repeat,
        passed=_passed(record),
        status=result.status,
        turn_outputs=result.turn_outputs,
        tool_calls=result.tool_calls,
        end_state=result.end_state,
        grades=record.grades,
    )


def _expectation(scenario: Scenario) -> ScenarioExpectation:
    shown = set(ScenarioExpectation.model_fields)
    return ScenarioExpectation.model_validate(scenario.expected.model_dump(include=shown))


def _scenario(
    scenario: Scenario, final: Records, baseline: Records, repeats: Sequence[int]
) -> ActionScenario:
    return ActionScenario(
        id=scenario.id,
        category=scenario.category,
        turns=scenario.turns,
        expected=_expectation(scenario),
        rationale=scenario.rationale,
        baseline=[
            RepeatOutcome(repeat=n, passed=_passed(_record(baseline, scenario.id, n)))
            for n in repeats
        ],
        final=[_scenario_run(_record(final, scenario.id, n)) for n in repeats],
    )


def build_scenario_set(config: Config, source: SetSource) -> ScenarioSet:
    final_dir = config.paths.runs / source.final
    baseline_dir = config.paths.runs / source.baseline
    final, baseline = _records(final_dir), _records(baseline_dir)
    summary = _variant(final_dir, final)
    repeats = [repeat.repeat for repeat in summary.repeats]
    scenarios = load_split_scenarios(config.paths.data, "test", source.suite)
    return ScenarioSet(
        id=source.id,
        label=source.label,
        baseline=_variant(baseline_dir, baseline),
        final=summary,
        gates=_gates(config, source, final_dir),
        scenarios=[_scenario(scenario, final, baseline, repeats) for scenario in scenarios],
    )


def build_actions_bundle(config: Config) -> ActionsBundle:
    return ActionsBundle(
        pipeline=ACTION_PIPELINE,
        sets=[build_scenario_set(config, source) for source in SET_SOURCES],
    )


def export_actions(config: Config, output: Path = DEFAULT_ACTIONS_PATH) -> Path:
    """Compact JSON: the file is generated, and indenting it would add about half its size."""
    bundle = build_actions_bundle(config)
    output.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(bundle.model_dump(mode="json"), ensure_ascii=False, separators=(",", ":"))
    output.write_text(payload + "\n", encoding="utf-8")
    return output
