"""Pipelines: named steps run in order with tracing, caching, retries and budgets."""

import time
import uuid
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import Any

from pydantic import JsonValue, TypeAdapter
from pydantic_core import to_jsonable_python

from harness.cache import ModelCache
from harness.caller import (
    AttemptUsage,
    Budget,
    BudgetExceededError,
    ModelCaller,
    ReplayMissError,
    RunLedger,
)
from harness.models import RunStatus, StepStatus, TraceEvent
from harness.tracing import TraceWriter

MAX_ATTEMPTS = 2
_JSON_VALUE = TypeAdapter[JsonValue](JsonValue)


@dataclass(frozen=True)
class Verdict:
    """A validator's answer: ok, or a failure reason that the retry can mention in its prompt."""

    ok: bool
    reason: str = ""

    @classmethod
    def passed(cls) -> "Verdict":
        return cls(ok=True)

    @classmethod
    def failed(cls, reason: str) -> "Verdict":
        return cls(ok=False, reason=reason)


def typed_output[T](outputs: Mapping[str, object], name: str, expected: type[T]) -> T:
    """The output of step `name`, checked to be an `expected`. Raises KeyError if it never ran."""
    value = outputs[name]
    if not isinstance(value, expected):
        raise TypeError(f"output of step {name!r} is {type(value).__name__}, not {expected}")
    return value


@dataclass(frozen=True)
class StepContext[I]:
    """Everything a step function may read."""

    input: I
    outputs: Mapping[str, object]
    attempt: int
    previous_failure: str | None
    model: ModelCaller

    def output[T](self, name: str, expected: type[T]) -> T:
        """Output of an earlier step, with its type checked."""
        return typed_output(self.outputs, name, expected)


@dataclass(frozen=True)
class Step[I, T]:
    """One named unit of work.

    run: produces the step output (a pydantic model or any JSON-like value).
    validator: optional check of the output; one failure retries the step once.
    when: if given and false, the step is skipped (no trace event, no output).
    stop_after: if given and true for the output, the run completes without the later steps.
    describe_input: what to record as the step input in the trace; defaults to the run input.
    """

    name: str
    run: Callable[[StepContext[I]], T]
    validator: Callable[[T, StepContext[I]], Verdict] | None = None
    when: Callable[[StepContext[I]], bool] | None = None
    stop_after: Callable[[T], bool] | None = None
    describe_input: Callable[[StepContext[I]], object] | None = None


@dataclass(frozen=True)
class StepFailure:
    """Why a run ended before completing."""

    step: str
    status: StepStatus
    reason: str


@dataclass(frozen=True)
class RunOutcome[I]:
    """What the pipeline's `finish` function receives, whatever happened."""

    input: I
    outputs: Mapping[str, object]
    status: RunStatus
    failure: StepFailure | None

    def output[T](self, name: str, expected: type[T]) -> T:
        return typed_output(self.outputs, name, expected)


@dataclass(frozen=True)
class RunResult[R]:
    """What `Pipeline.run` returns."""

    result: R
    trace_id: str
    status: RunStatus


@dataclass(frozen=True)
class RunSettings:
    """Where a pipeline keeps traces and cache, and how it limits a run."""

    traces_dir: Path
    cache: ModelCache
    replay: bool = False
    budget: Budget = field(default_factory=Budget)


@dataclass(frozen=True)
class _Attempt:
    status: StepStatus
    output: object
    reason: str
    traced_input: JsonValue
    traced_output: JsonValue
    elapsed_ms: float


@dataclass(frozen=True)
class _RunScope[I]:
    """Everything fixed for the duration of one run."""

    input: I
    trace_id: str
    writer: TraceWriter
    ledger: RunLedger


class Pipeline[I, R]:
    """A named list of steps plus a `finish` function that builds the caller's result.

    `finish` always runs, including after a failure or a budget stop, so the caller always
    gets a result. A pipeline holds no run state and may be run from many threads.
    """

    def __init__(
        self,
        name: str,
        steps: Sequence[Step[I, Any]],
        finish: Callable[[RunOutcome[I]], R],
        settings: RunSettings,
    ) -> None:
        self.name = name
        self._steps = tuple(steps)
        self._finish = finish
        self._settings = settings

    def run(self, input: I, *, trace_id: str | None = None) -> RunResult[R]:  # noqa: A002
        resolved_trace_id = trace_id if trace_id is not None else uuid.uuid4().hex
        with TraceWriter(self._settings.traces_dir, resolved_trace_id) as writer:
            ledger = RunLedger(self._settings.budget)
            scope = _RunScope(input, resolved_trace_id, writer, ledger)
            outcome = self._execute(scope)
        return RunResult(self._finish(outcome), resolved_trace_id, outcome.status)

    def _execute(self, scope: _RunScope[I]) -> RunOutcome[I]:
        outputs: dict[str, object] = {}
        for step in self._steps:
            if not self._should_run(step, scope, outputs):
                continue
            failure = self._run_step(step, scope, outputs)
            if failure is not None:
                return RunOutcome(scope.input, outputs, _run_status(failure), failure)
            if step.stop_after is not None and step.stop_after(outputs[step.name]):
                break
        return RunOutcome(scope.input, outputs, RunStatus.COMPLETED, None)

    def _should_run(
        self, step: Step[I, Any], scope: _RunScope[I], outputs: Mapping[str, object]
    ) -> bool:
        if step.when is None:
            return True
        return step.when(self._context(scope, outputs, 1, None, self._caller(scope)))

    def _run_step(
        self, step: Step[I, Any], scope: _RunScope[I], outputs: dict[str, object]
    ) -> StepFailure | None:
        previous_failure: str | None = None
        for attempt_number in range(1, MAX_ATTEMPTS + 1):
            caller = self._caller(scope)
            context = self._context(scope, outputs, attempt_number, previous_failure, caller)
            attempt = self._attempt(step, context)
            event = _event(scope.trace_id, step.name, attempt_number, attempt, caller.usage())
            scope.writer.write(event)
            if attempt.status is StepStatus.OK:
                outputs[step.name] = attempt.output
                return None
            previous_failure = attempt.reason
            if attempt.status is not StepStatus.VALIDATION_FAILED:
                break
        return StepFailure(step.name, attempt.status, attempt.reason)

    def _attempt(self, step: Step[I, Any], context: StepContext[I]) -> _Attempt:
        started = time.perf_counter()
        traced_input: JsonValue = None
        traced_output: JsonValue = None
        output: object = None
        status = StepStatus.OK
        reason = ""
        try:
            source = context.input if step.describe_input is None else step.describe_input(context)
            traced_input = _to_json(source)
            output = step.run(context)
            traced_output = _to_json(output)
            if step.validator is not None:
                verdict = step.validator(output, context)
                if not verdict.ok:
                    status, reason = StepStatus.VALIDATION_FAILED, verdict.reason
        except BudgetExceededError as error:
            status, reason, output = StepStatus.BUDGET_EXCEEDED, str(error), None
        except ReplayMissError as error:
            status, reason, output = StepStatus.REPLAY_MISS, str(error), None
        except Exception as error:  # noqa: BLE001 - any step failure must become a trace event
            status, reason = StepStatus.ERROR, f"{type(error).__name__}: {error}"
            output, traced_output = None, None
        elapsed_ms = (time.perf_counter() - started) * 1000
        return _Attempt(status, output, reason, traced_input, traced_output, elapsed_ms)

    def _caller(self, scope: _RunScope[I]) -> ModelCaller:
        return ModelCaller(self._settings.cache, scope.ledger, replay=self._settings.replay)

    @staticmethod
    def _context(
        scope: _RunScope[I],
        outputs: Mapping[str, object],
        attempt: int,
        previous_failure: str | None,
        caller: ModelCaller,
    ) -> StepContext[I]:
        snapshot = MappingProxyType(dict(outputs))
        return StepContext(scope.input, snapshot, attempt, previous_failure, caller)


def _to_json(value: object) -> JsonValue:
    return _JSON_VALUE.validate_python(to_jsonable_python(value))


def _run_status(failure: StepFailure) -> RunStatus:
    if failure.status is StepStatus.BUDGET_EXCEEDED:
        return RunStatus.BUDGET_EXCEEDED
    return RunStatus.FAILED


def _duration_ms(attempt: _Attempt, usage: AttemptUsage) -> float:
    """Own work at its real speed, plus model calls at the speed recorded when first made."""
    own_work_ms = max(attempt.elapsed_ms - usage.elapsed_ms, 0.0)
    return own_work_ms + usage.recorded_duration_ms


def _event(
    trace_id: str, step_name: str, attempt_number: int, attempt: _Attempt, usage: AttemptUsage
) -> TraceEvent:
    return TraceEvent(
        trace_id=trace_id,
        step=step_name,
        input=attempt.traced_input,
        output=attempt.traced_output,
        duration_ms=_duration_ms(attempt, usage),
        input_tokens=usage.input_tokens,
        output_tokens=usage.output_tokens,
        cost_usd=usage.cost_usd,
        cache_hit=usage.all_cache_hits,
        attempt=attempt_number,
        status=attempt.status,
        error=attempt.reason if attempt.status is not StepStatus.OK else None,
    )
