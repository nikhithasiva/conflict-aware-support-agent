"""Command `evals`. The only module that wires harness, evalkit and the pipelines together."""

import argparse
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from evalkit.failures import format_review, review_failures
from evalkit.orchestrate import EvalOutcome, EvalSetup, run_eval
from harness import ModelCache, RunSettings
from pipeline.action_eval import (
    ACTIONS_SUITE,
    HARD_SUITE,
    ActionEvalRequest,
    action_paths,
    run_action_eval,
)
from pipeline.action_registry import ACTION_RUNNER_BUILDERS, ActionRunnerBuilder
from pipeline.comparison import compare_strategies, format_comparison
from pipeline.config import Config, load_config
from pipeline.dataset import load_contradictions, load_split_tickets
from pipeline.diagnostics import diagnose_retrieval, format_findings
from pipeline.embeddings import Embedder, FastEmbedEmbedder
from pipeline.metrics import build_gates, build_metrics, ticket_to_case
from pipeline.registry import PIPELINE_BUILDERS, PipelineBuilder, build_factories
from pipeline.retrieve import build_retriever
from schemas.common import Split
from schemas.conflict import Contradiction

DEFAULT_REPEATS = {"dev": 1, "test": 3}
NO_PIPELINES_MESSAGE = "evals: no pipelines registered yet (see pipeline/registry.py)"
NO_ACTION_RUNNERS_MESSAGE = (
    "evals: no action runners registered yet (see pipeline/action_registry.py)"
)
SUITES = ("answers", "actions", "actions-hard", "all")


@dataclass(frozen=True)
class Dependencies:
    """What the command runs on; tests pass fakes, the real command uses `default_dependencies`."""

    config: Config
    registry: Mapping[str, PipelineBuilder]
    embedder: Embedder
    action_registry: Mapping[str, ActionRunnerBuilder] = field(default_factory=dict)


def default_dependencies() -> Dependencies:
    config = load_config()
    if config.models.embedding_provider != "fastembed":
        raise ValueError(f"unsupported embedding provider {config.models.embedding_provider!r}")
    embedder = FastEmbedEmbedder(config.models.embedding)
    return Dependencies(config, PIPELINE_BUILDERS, embedder, ACTION_RUNNER_BUILDERS)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="evals", description="Run a suite over a dataset split and score it."
    )
    parser.add_argument(
        "--suite",
        choices=SUITES,
        default="answers",
        help="answer tickets, action scenarios, the harder round-2 scenarios, or all, which leaves "
        "round 2 out (default: answers)",
    )
    parser.add_argument(
        "--split",
        choices=("dev", "test"),
        default=None,
        help="dataset split (default: test; dev for retrieval)",
    )
    parser.add_argument(
        "--repeats",
        type=int,
        default=None,
        metavar="N",
        help="runs per pipeline and ticket (default: 1 on dev, 3 on test)",
    )
    parser.add_argument(
        "--replay", action="store_true", help="score from the cache; no model calls, no API key"
    )
    parser.add_argument(
        "--gate", action="store_true", help="exit non-zero when a metric crosses its threshold"
    )
    subcommands = parser.add_subparsers(dest="command")
    failures = subcommands.add_parser("failures", help="print each failed case with its trace")
    retrieval = subcommands.add_parser(
        "retrieval", help="dev only: are the expected articles in the top-k for each ticket?"
    )
    retrieval.add_argument(
        "--compare", action="store_true", help="score every retrieval strategy and pick one"
    )
    for subcommand in (failures, retrieval):
        subcommand.add_argument(
            "--split", choices=("dev", "test"), default=argparse.SUPPRESS, help=argparse.SUPPRESS
        )
    failures.add_argument("--suite", choices=SUITES, default=argparse.SUPPRESS, help="which suite")
    return parser


def main(argv: Sequence[str] | None = None, dependencies: Dependencies | None = None) -> int:
    arguments = build_parser().parse_args(argv)
    resolved = dependencies if dependencies is not None else default_dependencies()
    if arguments.command == "failures":
        return _print_failures(resolved.config, arguments.split or "test", arguments.suite)
    if arguments.command == "retrieval":
        return _print_retrieval(resolved, arguments)
    return _run_evals(resolved, arguments)


def _run_evals(dependencies: Dependencies, arguments: argparse.Namespace) -> int:
    answers = arguments.suite in ("answers", "all")
    actions = arguments.suite in ("actions", "actions-hard", "all")
    missing = [
        message
        for wanted, registry, message in (
            (answers, dependencies.registry, NO_PIPELINES_MESSAGE),
            (actions, dependencies.action_registry, NO_ACTION_RUNNERS_MESSAGE),
        )
        if wanted and not registry
    ]
    if missing:
        print("\n".join(missing), file=sys.stderr)
        return 2
    exit_codes = [0]
    if answers:
        exit_codes.append(_run_answers(dependencies, arguments))
    if actions:
        exit_codes.append(_run_actions(dependencies, arguments))
    return max(exit_codes) if arguments.gate else 0


def _run_actions(dependencies: Dependencies, arguments: argparse.Namespace) -> int:
    split: str = arguments.split or "test"
    request = ActionEvalRequest(
        config=dependencies.config,
        registry=dependencies.action_registry,
        split="dev" if split == "dev" else "test",
        repeats=arguments.repeats or DEFAULT_REPEATS[split],
        replay=arguments.replay,
        suite=HARD_SUITE if arguments.suite == HARD_SUITE.name else ACTIONS_SUITE,
    )
    outcome, setup = run_action_eval(request)
    _print_outcome(outcome, setup)
    return outcome.exit_code


def _run_answers(dependencies: Dependencies, arguments: argparse.Namespace) -> int:
    config = dependencies.config
    split: str = arguments.split or "test"
    repeats: int = arguments.repeats or DEFAULT_REPEATS[split]
    contradictions = load_contradictions(config.paths.conflicts)
    cases = [ticket_to_case(ticket, contradictions) for ticket in load_split_tickets(config, split)]
    traces_dir = config.paths.traces_for(split)
    cache = ModelCache(config.paths.cache)
    settings = RunSettings(traces_dir, cache, replay=arguments.replay, budget=config.run_budget)
    retriever = build_retriever(config, cache, dependencies.embedder, replay=arguments.replay)
    factories = build_factories(dependencies.registry, config, settings, retriever)
    setup = EvalSetup(
        metrics=build_metrics(),
        gates=build_gates(config.gate.contradictions_caught_min, config.gate.false_escalations_max),
        runs_dir=config.paths.runs_for(split),
        traces_dir=traces_dir,
        split="dev" if split == "dev" else "test",
        repeats=repeats,
    )
    outcome = run_eval(
        factories, cases, setup, log_test_run=split == "test" and not arguments.replay
    )
    _print_outcome(outcome, setup)
    return outcome.exit_code


def _print_outcome(outcome: EvalOutcome, setup: EvalSetup) -> None:
    for gate in outcome.report.gates:
        verdict = "PASS" if gate.passed else "FAIL"
        print(f"{verdict} {gate.gate}: {gate.observed}/{gate.out_of} (threshold {gate.threshold})")
    print(f"report: {setup.runs_dir / 'report.md'}")


def _print_failures(config: Config, split: str, suite: str) -> int:
    locations: list[tuple[Path, Path]] = []
    if suite in ("answers", "all"):
        locations.append((config.paths.runs_for(split), config.paths.traces_for(split)))
    if suite in ("actions", "all"):
        paths = action_paths(config, split)
        locations.append((paths.runs, paths.traces))
    if suite == HARD_SUITE.name:
        paths = action_paths(config, split, HARD_SUITE)
        locations.append((paths.runs, paths.traces))
    reviews = [review for runs, traces in locations for review in review_failures(runs, traces)]
    if not reviews:
        print("no failed cases")
    for review in reviews:
        print(format_review(review))
    return 0


def _print_retrieval(dependencies: Dependencies, arguments: argparse.Namespace) -> int:
    split: str = arguments.split or "dev"
    if split != "dev":
        print("evals retrieval: the diagnostic runs on the dev split only", file=sys.stderr)
        return 2
    config = dependencies.config
    cache = ModelCache(config.paths.cache)
    tickets = load_split_tickets(config, split)
    contradictions = _dev_contradictions(config)
    if arguments.compare:
        scores = compare_strategies(
            config, cache, dependencies.embedder, tickets, contradictions, replay=arguments.replay
        )
        print(format_comparison(scores))
        return 0
    retriever = build_retriever(config, cache, dependencies.embedder, replay=arguments.replay)
    findings = diagnose_retrieval(tickets, retriever, contradictions)
    print(format_findings(findings, config.retrieval.top_k))
    return 0


def _dev_contradictions(config: Config) -> dict[str, Contradiction]:
    contradictions = load_contradictions(config.paths.conflicts)
    return {key: entry for key, entry in contradictions.items() if entry.split is Split.DEV}
