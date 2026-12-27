"""The single place action runners are registered, and the adapter that lets evalkit run them.

To add an agent, write a builder `(ActionRunContext) -> ActionRunner` and add one entry to
`ACTION_RUNNER_BUILDERS`. A runner writes its traces into `context.traces_dir`, one file per
scenario or per turn, each named `action_trace_id(repeat, scenario.id)` plus an optional suffix
starting with a punctuation mark.
"""

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path

from pydantic import JsonValue

from evalkit.runner import PipelineFactory
from pipeline.config import Config
from schemas.actions import ActionRunResult, Scenario

ActionRunner = Callable[[Scenario, int], ActionRunResult]
"""(scenario, repeat) -> what the run left behind. Called from several threads at once."""


@dataclass(frozen=True)
class ActionRunContext:
    config: Config
    replay: bool
    traces_dir: Path
    cache_dir: Path


ActionRunnerBuilder = Callable[[ActionRunContext], ActionRunner]


def _build_tool_agent(context: ActionRunContext) -> ActionRunner:
    """The tool-calling agent. Imported here because `agent` itself imports `pipeline`."""
    from agent.runner import build_action_runner

    return build_action_runner(
        context.config,
        replay=context.replay,
        traces_dir=context.traces_dir,
        cache_dir=context.cache_dir,
    )


ACTION_RUNNER_BUILDERS: dict[str, ActionRunnerBuilder] = {"tool_agent": _build_tool_agent}


def action_trace_id(repeat: int, scenario_id: str) -> str:
    return f"actions-r{repeat}-{scenario_id}"


def _natural_order(path: Path) -> list[tuple[int, str]]:
    """So that a "-t10" suffix sorts after "-t2"."""
    parts = re.split(r"(\d+)", path.stem)
    return [(int(part), "") if part.isdigit() else (-1, part) for part in parts]


def trace_files(traces_dir: Path, trace_id: str) -> list[Path]:
    """The trace file of `trace_id` and its suffixed ones, never those of a longer id."""
    own_name = re.compile(rf"{re.escape(trace_id)}(?:[^A-Za-z0-9].*)?")
    found = [path for path in traces_dir.glob("*.jsonl") if own_name.fullmatch(path.stem)]
    return sorted(found, key=_natural_order)


@dataclass(frozen=True)
class TraceDirs:
    """Where the runner writes, and where the one-file-per-run traces for evalkit go."""

    written: Path
    combined: Path


def _combine_traces(directories: TraceDirs, trace_id: str) -> None:
    """evalkit reads exactly one `{trace_id}.jsonl`, so join a run's files into that."""
    lines = [
        line
        for path in trace_files(directories.written, trace_id)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    directories.combined.mkdir(parents=True, exist_ok=True)
    content = "".join(f"{line}\n" for line in lines)
    (directories.combined / f"{trace_id}.jsonl").write_text(content, encoding="utf-8")


class ActionPipeline:
    """Makes an `ActionRunner` satisfy evalkit's `Pipeline` protocol."""

    def __init__(
        self,
        runner: ActionRunner,
        repeat: int,
        scenarios: Mapping[str, Scenario],
        directories: TraceDirs,
    ) -> None:
        self._runner = runner
        self._repeat = repeat
        self._scenarios = scenarios
        self._directories = directories

    def run(self, input: JsonValue) -> tuple[object, str]:  # noqa: A002
        if not isinstance(input, dict):
            raise TypeError("an action case input is an object with a scenario_id")
        scenario = self._scenarios[str(input["scenario_id"])]
        trace_id = action_trace_id(self._repeat, scenario.id)
        for stale in trace_files(self._directories.written, trace_id):
            stale.unlink()
        result = self._runner(scenario, self._repeat)
        _combine_traces(self._directories, trace_id)
        return result, trace_id


def build_action_factories(
    builders: Mapping[str, ActionRunnerBuilder],
    context: ActionRunContext,
    scenarios: Mapping[str, Scenario],
    combined_traces_dir: Path,
) -> dict[str, PipelineFactory]:
    """One evalkit factory per registered runner: repeat number -> runnable pipeline."""
    directories = TraceDirs(context.traces_dir, combined_traces_dir)

    def factory_for(builder: ActionRunnerBuilder) -> PipelineFactory:
        runner = builder(context)

        def factory(repeat: int) -> ActionPipeline:
            return ActionPipeline(runner, repeat, scenarios, directories)

        return factory

    return {name: factory_for(builder) for name, builder in builders.items()}
