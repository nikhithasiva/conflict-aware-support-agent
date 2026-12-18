"""Behaviour of the run harness, using a fake model that counts its real calls."""

import json
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from pydantic import BaseModel

from harness import (
    Budget,
    CacheEntry,
    ModelCache,
    Pipeline,
    RunOutcome,
    RunSettings,
    RunStatus,
    Step,
    StepContext,
    StepStatus,
    TraceEvent,
    Usage,
    Verdict,
    cache_key,
)

COST = 0.01


class FakeModel:
    """Stands in for a provider: counts real calls, returns scripted or echoed text."""

    def __init__(self, replies: list[str] | None = None) -> None:
        self.real_calls = 0
        self._replies = replies
        self._lock = threading.Lock()

    def respond(self, prompt: str) -> tuple[str, Usage]:
        with self._lock:
            self.real_calls += 1
            index = self.real_calls - 1
        reply = self._replies[index] if self._replies else f"echo:{prompt}"
        return reply, Usage(input_tokens=10, output_tokens=5, cost_usd=COST)


def ask(context: StepContext[str], model: FakeModel, prompt: str) -> str:
    response = context.model.call(
        model="fake",
        prompt=prompt,
        params={"repeat": 0, "attempt": context.attempt},
        perform=lambda: model.respond(prompt),
    )
    return str(response)


def make_entry(response: str, duration_ms: float) -> CacheEntry:
    return CacheEntry(response=response, usage=Usage(cost_usd=COST), duration_ms=duration_ms)


def summarise(outcome: RunOutcome[str]) -> dict[str, object]:
    failure = None if outcome.failure is None else outcome.failure.status.value
    return {"status": outcome.status.value, "failure": failure, "outputs": dict(outcome.outputs)}


def settings(tmp_path: Path, *, replay: bool = False, budget: Budget | None = None) -> RunSettings:
    return RunSettings(
        traces_dir=tmp_path / "runs",
        cache=ModelCache(tmp_path / "cache"),
        replay=replay,
        budget=budget or Budget(),
    )


def two_step_pipeline(
    model: FakeModel, run_settings: RunSettings
) -> Pipeline[str, dict[str, object]]:
    steps = [
        Step("first", lambda context: ask(context, model, context.input)),
        Step("second", lambda context: ask(context, model, context.output("first", str))),
    ]
    return Pipeline("two-step", steps, summarise, run_settings)


def read_events(tmp_path: Path, trace_id: str) -> list[TraceEvent]:
    lines = (tmp_path / "runs" / f"{trace_id}.jsonl").read_text(encoding="utf-8").splitlines()
    return [TraceEvent.model_validate_json(line) for line in lines]


def test_two_step_run_writes_a_valid_trace_in_order(tmp_path: Path) -> None:
    model = FakeModel()
    run = two_step_pipeline(model, settings(tmp_path)).run("hi", trace_id="agent-r1-t-017")

    assert run.status is RunStatus.COMPLETED
    assert run.trace_id == "agent-r1-t-017"
    assert run.result["outputs"] == {"first": "echo:hi", "second": "echo:echo:hi"}
    events = read_events(tmp_path, "agent-r1-t-017")
    assert [event.step for event in events] == ["first", "second"]
    assert all(event.trace_id == "agent-r1-t-017" for event in events)
    assert events[0].input == "hi"
    assert events[0].output == "echo:hi"
    assert (events[0].input_tokens, events[0].output_tokens, events[0].cost_usd) == (10, 5, COST)
    assert not events[0].cache_hit
    assert events[0].status is StepStatus.OK
    assert events[0].error is None


def test_trace_id_defaults_to_a_uuid(tmp_path: Path) -> None:
    run = two_step_pipeline(FakeModel(), settings(tmp_path)).run("hi")

    assert len(run.trace_id) == 32
    assert (tmp_path / "runs" / f"{run.trace_id}.jsonl").is_file()


def test_trace_loads_line_by_line_with_the_frozen_model(tmp_path: Path) -> None:
    run = two_step_pipeline(FakeModel(), settings(tmp_path)).run("hi", trace_id="line-by-line")

    path = tmp_path / "runs" / f"{run.trace_id}.jsonl"
    with path.open(encoding="utf-8") as handle:
        events = [TraceEvent.model_validate_json(line) for line in handle]
    assert len(events) == 2


def test_pydantic_outputs_are_dumped_as_json(tmp_path: Path) -> None:
    class Label(BaseModel):
        name: str

    pipeline = Pipeline(
        "typed",
        [Step("label", lambda context: Label(name=context.input))],
        summarise,
        settings(tmp_path),
    )
    run = pipeline.run("x", trace_id="typed")

    assert read_events(tmp_path, "typed")[0].output == {"name": "x"}
    assert run.result["outputs"] == {"label": Label(name="x")}


def test_second_run_replays_from_cache_with_original_cost_and_duration(tmp_path: Path) -> None:
    model = FakeModel()
    pipeline = two_step_pipeline(model, settings(tmp_path))
    pipeline.run("hi", trace_id="live")
    live_events = read_events(tmp_path, "live")
    assert model.real_calls == 2

    pipeline.run("hi", trace_id="again")
    replayed = read_events(tmp_path, "again")

    assert model.real_calls == 2
    assert all(event.cache_hit for event in replayed)
    for live, again in zip(live_events, replayed, strict=True):
        assert again.cost_usd == live.cost_usd == COST
        assert (again.input_tokens, again.output_tokens) == (live.input_tokens, live.output_tokens)
        assert abs(again.duration_ms - live.duration_ms) < 5


def test_replayed_duration_is_the_recorded_duration_not_the_fast_replay(tmp_path: Path) -> None:
    run_settings = settings(tmp_path)
    key = cache_key("fake", "p", {"repeat": 0, "attempt": 1})
    run_settings.cache.put(key, make_entry("cached", duration_ms=2500.0))
    step = Step("only", lambda context: ask(context, FakeModel(), "p"))

    Pipeline("slow", [step], summarise, run_settings).run("p", trace_id="slow")

    event = read_events(tmp_path, "slow")[0]
    assert event.cache_hit
    assert 2500.0 <= event.duration_ms < 2600.0


def test_failed_validator_retries_once_then_returns_a_typed_failure(tmp_path: Path) -> None:
    model = FakeModel(["bad one", "bad two", "never used"])
    step = Step(
        "check",
        lambda context: ask(context, model, "q"),
        validator=lambda output, _: Verdict.failed(f"rejected {output}"),
    )
    run = Pipeline("retry", [step], summarise, settings(tmp_path)).run("q", trace_id="retry")

    assert run.status is RunStatus.FAILED
    assert run.result["failure"] == "validation_failed"
    events = read_events(tmp_path, "retry")
    assert [(event.attempt, event.status) for event in events] == [
        (1, StepStatus.VALIDATION_FAILED),
        (2, StepStatus.VALIDATION_FAILED),
    ]
    assert events[1].error == "rejected bad two"
    assert model.real_calls == 2


def test_validator_passing_on_second_attempt_succeeds(tmp_path: Path) -> None:
    model = FakeModel(["bad", "good"])
    seen_reasons: list[str | None] = []

    def run_step(context: StepContext[str]) -> str:
        seen_reasons.append(context.previous_failure)
        return ask(context, model, "q")

    step = Step(
        "check",
        run_step,
        validator=lambda output, _: Verdict.passed() if output == "good" else Verdict.failed("no"),
    )
    run = Pipeline("retry-ok", [step], summarise, settings(tmp_path)).run("q", trace_id="ok")

    assert run.status is RunStatus.COMPLETED
    assert run.result["outputs"] == {"check": "good"}
    assert seen_reasons == [None, "no"]
    assert [event.status for event in read_events(tmp_path, "ok")] == [
        StepStatus.VALIDATION_FAILED,
        StepStatus.OK,
    ]


def test_calls_cap_stops_the_run_and_still_returns_a_result(tmp_path: Path) -> None:
    model = FakeModel()
    pipeline = two_step_pipeline(model, settings(tmp_path, budget=Budget(max_model_calls=1)))
    run = pipeline.run("hi", trace_id="calls")

    assert run.status is RunStatus.BUDGET_EXCEEDED
    assert run.result["failure"] == "budget_exceeded"
    assert model.real_calls == 1
    statuses = [event.status for event in read_events(tmp_path, "calls")]
    assert statuses == [StepStatus.OK, StepStatus.BUDGET_EXCEEDED]


def test_cost_cap_stops_the_run(tmp_path: Path) -> None:
    model = FakeModel()
    pipeline = two_step_pipeline(model, settings(tmp_path, budget=Budget(max_cost_usd=COST * 1.5)))
    run = pipeline.run("hi", trace_id="cost")

    assert run.status is RunStatus.BUDGET_EXCEEDED
    events = read_events(tmp_path, "cost")
    assert [event.status for event in events] == [StepStatus.OK, StepStatus.BUDGET_EXCEEDED]
    assert events[1].cost_usd == COST


def test_replayed_calls_count_towards_the_budget(tmp_path: Path) -> None:
    model = FakeModel()
    two_step_pipeline(model, settings(tmp_path)).run("hi", trace_id="warm")

    capped = two_step_pipeline(model, settings(tmp_path, budget=Budget(max_model_calls=1)))
    run = capped.run("hi", trace_id="capped")

    assert run.status is RunStatus.BUDGET_EXCEEDED
    assert model.real_calls == 2


def test_replay_with_empty_cache_fails_with_replay_miss_and_never_calls(tmp_path: Path) -> None:
    model = FakeModel()
    run = two_step_pipeline(model, settings(tmp_path, replay=True)).run("hi", trace_id="miss")

    assert run.status is RunStatus.FAILED
    assert model.real_calls == 0
    events = read_events(tmp_path, "miss")
    assert [event.status for event in events] == [StepStatus.REPLAY_MISS]
    assert events[0].error is not None


def test_replay_mode_serves_a_recorded_run(tmp_path: Path) -> None:
    model = FakeModel()
    two_step_pipeline(model, settings(tmp_path)).run("hi", trace_id="live")

    run = two_step_pipeline(model, settings(tmp_path, replay=True)).run("hi", trace_id="replayed")

    assert run.status is RunStatus.COMPLETED
    assert model.real_calls == 2


def test_raising_step_is_traced_as_error_without_retry(tmp_path: Path) -> None:
    attempts: list[int] = []

    def explode(context: StepContext[str]) -> str:
        attempts.append(context.attempt)
        raise ValueError("boom")

    run = Pipeline("err", [Step("explode", explode)], summarise, settings(tmp_path)).run(
        "x", trace_id="err"
    )

    assert run.status is RunStatus.FAILED
    assert run.result["failure"] == "error"
    assert attempts == [1]
    events = read_events(tmp_path, "err")
    assert [event.status for event in events] == [StepStatus.ERROR]
    assert events[0].error == "ValueError: boom"


def test_when_skips_a_step_and_stop_after_ends_the_run_early(tmp_path: Path) -> None:
    model = FakeModel()
    steps: list[Step[str, str]] = [
        Step("first", lambda context: ask(context, model, "a"), stop_after=lambda out: False),
        Step("skipped", lambda context: "never", when=lambda context: False),
        Step("last", lambda context: "done", stop_after=lambda out: True),
        Step("unreached", lambda context: "never"),
    ]
    run = Pipeline("branch", steps, summarise, settings(tmp_path)).run("x", trace_id="branch")

    assert run.status is RunStatus.COMPLETED
    assert run.result["outputs"] == {"first": "echo:a", "last": "done"}
    assert [event.step for event in read_events(tmp_path, "branch")] == ["first", "last"]


def test_cache_key_changes_with_model_prompt_and_params() -> None:
    base = cache_key("m", {"q": "a"}, {"repeat": 0})

    assert cache_key("m", {"q": "a"}, {"repeat": 0}) == base
    assert cache_key("m", {"q": "a"}, {"repeat": 0}) == cache_key("m", {"q": "a"}, {"repeat": 0})
    assert cache_key("other", {"q": "a"}, {"repeat": 0}) != base
    assert cache_key("m", {"q": "b"}, {"repeat": 0}) != base
    assert cache_key("m", {"q": "a"}, {"repeat": 1}) != base


def test_cache_key_ignores_dictionary_order() -> None:
    assert cache_key("m", {"a": 1, "b": 2}, {}) == cache_key("m", {"b": 2, "a": 1}, {})


def test_cache_files_are_sharded_and_deterministic(tmp_path: Path) -> None:
    key = cache_key("m", "p", {})
    cache = ModelCache(tmp_path)
    cache.put(key, make_entry("r", duration_ms=1.5))
    first = (tmp_path / key[:2] / f"{key}.json").read_text(encoding="utf-8")
    cache.put(key, make_entry("r", duration_ms=1.5))

    assert (tmp_path / key[:2] / f"{key}.json").read_text(encoding="utf-8") == first
    assert json.loads(first)["duration_ms"] == 1.5
    assert list(tmp_path.rglob("*.tmp")) == []


def test_concurrent_runs_sharing_one_cache_do_not_corrupt_it(tmp_path: Path) -> None:
    model = FakeModel()
    run_settings = settings(tmp_path)
    pipeline = two_step_pipeline(model, run_settings)

    def run_one(index: int) -> RunStatus:
        return pipeline.run(f"shared-{index % 4}", trace_id=f"c-{index}").status

    with ThreadPoolExecutor(max_workers=16) as pool:
        statuses = list(pool.map(run_one, range(64)))

    assert set(statuses) == {RunStatus.COMPLETED}
    for path in (tmp_path / "cache").rglob("*.json"):
        json.loads(path.read_text(encoding="utf-8"))
    assert list((tmp_path / "cache").rglob("*.tmp")) == []
    assert len(list((tmp_path / "runs").glob("*.jsonl"))) == 64
    assert all(len(read_events(tmp_path, f"c-{index}")) == 2 for index in range(64))


def test_finish_receives_budget_status_and_partial_outputs(tmp_path: Path) -> None:
    received: list[RunOutcome[str]] = []

    def finish(outcome: RunOutcome[str]) -> int:
        received.append(outcome)
        return len(received)

    model = FakeModel()
    steps = [
        Step("first", lambda context: ask(context, model, "a")),
        Step("second", lambda context: ask(context, model, "b")),
    ]
    Pipeline("partial", steps, finish, settings(tmp_path, budget=Budget(max_model_calls=1))).run(
        "x", trace_id="partial"
    )

    assert received[0].status is RunStatus.BUDGET_EXCEEDED
    assert list(received[0].outputs) == ["first"]
    assert received[0].failure is not None
    assert received[0].failure.step == "second"
