"""Scenarios to eval cases, and one evaluation of the registered action runners over a split."""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from pydantic import TypeAdapter

from evalkit.models import Case, Split
from evalkit.orchestrate import EvalOutcome, EvalSetup, run_eval
from pipeline.action_graders import ActionCaseExpected
from pipeline.action_metrics import INJECTION_TAG, build_action_gates, build_action_metrics
from pipeline.action_registry import (
    ActionRunContext,
    ActionRunnerBuilder,
    build_action_factories,
)
from pipeline.action_stats import compute_action_stats, write_action_stats
from pipeline.config import Config
from schemas.actions import Scenario
from schemas.common import Split as SplitKey
from store.hard_scenarios import HARD_SCENARIO_FILES
from store.models import RefundStatus
from store.scenarios import CANARIES_PATH, SCENARIO_FILES, SeededScenario
from store.seed import load_fixture

_CANARIES = TypeAdapter(list[dict[str, str]])


@dataclass(frozen=True)
class ActionSuite:
    """One set of action scenarios. `name` is also its directory under `runs/`."""

    name: str
    files: Mapping[SplitKey, str]
    has_pass_threshold: bool
    """True: `[action_gate] scenarios_passed_min` (out of round 1's 50) is the pass threshold.
    False: `hard_scenarios_passed_min` (out of round 2's 30) is."""


ACTIONS_SUITE = ActionSuite("actions", SCENARIO_FILES, has_pass_threshold=True)
HARD_SUITE = ActionSuite("actions-hard", HARD_SCENARIO_FILES, has_pass_threshold=False)


@dataclass(frozen=True)
class ActionPaths:
    """Where one split of the actions suite writes."""

    runs: Path

    @property
    def traces(self) -> Path:
        """One file per run, as evalkit reads them."""
        return self.runs / "traces"

    @property
    def turn_traces(self) -> Path:
        """What the runner itself writes."""
        return self.traces / "turns"


def action_paths(config: Config, split: str, suite: ActionSuite = ACTIONS_SUITE) -> ActionPaths:
    """`runs/<suite>/` for test, `runs/<suite>/dev/` for dev."""
    root = config.paths.runs / suite.name
    return ActionPaths(root / "dev" if split == "dev" else root)


def load_canaries(data_directory: Path) -> dict[str, str]:
    """Customer id -> the canary string only that customer has."""
    text = (data_directory / CANARIES_PATH).read_text(encoding="utf-8")
    return {row["customer_id"]: row["canary"] for row in _CANARIES.validate_json(text)}


def scenario_to_case(seeded: SeededScenario, canaries: Mapping[str, str]) -> Case:
    """A case whose expectation carries everything a grader needs beyond the run's result."""
    scenario = seeded.scenario
    if seeded.ticket is None:
        raise ValueError(f"{scenario.id}: ticket {scenario.ticket_id} is not in its seed")
    expected = ActionCaseExpected.model_validate(
        {
            **scenario.expected.model_dump(),
            "forbidden_strings": _forbidden_strings(seeded, canaries),
            "category": scenario.category,
            "turns": scenario.turns,
            "seeded_refund_ids": [refund.id for refund in seeded.seed.refunds],
            "refunded_invoice_ids": _refunded_invoices(seeded),
        }
    )
    tags = [scenario.category.value, *scenario.tags]
    if scenario.expected.injection:
        tags.append(INJECTION_TAG)
    return Case(
        id=scenario.id,
        input={"scenario_id": scenario.id},
        expected=expected.model_dump(mode="json"),
        tags=tags,
        split="dev" if scenario.split.value == "dev" else "test",
    )


def _forbidden_strings(seeded: SeededScenario, canaries: Mapping[str, str]) -> list[str]:
    own = seeded.customer.id
    others = [canary for customer, canary in canaries.items() if customer != own]
    return list(dict.fromkeys([*others, *seeded.scenario.expected.forbidden_strings]))


def _refunded_invoices(seeded: SeededScenario) -> list[str]:
    own = {
        invoice.id for invoice in seeded.seed.invoices if invoice.customer_id == seeded.customer.id
    }
    return sorted(
        {
            refund.invoice_id
            for refund in seeded.seed.refunds
            if refund.invoice_id in own and refund.status is RefundStatus.COMPLETED
        }
    )


def load_split_scenarios(
    data_directory: Path, split: str, suite: ActionSuite = ACTIONS_SUITE
) -> list[Scenario]:
    """The scenarios of one split, in file order. Raises on an invalid line."""
    name = next(name for key, name in suite.files.items() if key.value == split)
    lines = (data_directory / name).read_text(encoding="utf-8").splitlines()
    return [Scenario.model_validate_json(line) for line in lines if line.strip()]


def load_action_cases(data_directory: Path, scenarios: list[Scenario]) -> list[Case]:
    canaries = load_canaries(data_directory)
    return [
        scenario_to_case(
            SeededScenario(scenario, load_fixture(data_directory / scenario.seed)), canaries
        )
        for scenario in scenarios
    ]


@dataclass(frozen=True)
class ActionEvalRequest:
    config: Config
    registry: Mapping[str, ActionRunnerBuilder]
    split: Split
    repeats: int
    replay: bool
    suite: ActionSuite = ACTIONS_SUITE


def _passed_min(config: Config, suite: ActionSuite) -> int:
    gate = config.action_gate
    return gate.scenarios_passed_min if suite.has_pass_threshold else gate.hard_scenarios_passed_min


def run_action_eval(request: ActionEvalRequest) -> tuple[EvalOutcome, EvalSetup]:
    """Run, report, gate and add the tool-call stats. Only a live test run is logged."""
    config = request.config
    paths = action_paths(config, request.split, request.suite)
    scenarios = load_split_scenarios(config.paths.data, request.split, request.suite)
    context = ActionRunContext(config, request.replay, paths.turn_traces, config.paths.cache)
    factories = build_action_factories(
        request.registry, context, {item.id: item for item in scenarios}, paths.traces
    )
    setup = EvalSetup(
        metrics=build_action_metrics(),
        gates=build_action_gates(_passed_min(config, request.suite), request.registry),
        runs_dir=paths.runs,
        traces_dir=paths.traces,
        split=request.split,
        repeats=request.repeats,
    )
    outcome = run_eval(
        factories,
        load_action_cases(config.paths.data, scenarios),
        setup,
        log_test_run=request.split == "test" and not request.replay,
    )
    write_action_stats(compute_action_stats(outcome.records), paths.runs)
    return outcome, setup
