# harness

Runs a pipeline of named steps with tracing, model-call caching and replay, one retry on
validation failure, and per-run budgets. Standard library and pydantic only; it knows nothing
about what the steps do.

```python
from pathlib import Path
from harness import Budget, ModelCache, Pipeline, RunSettings, Step, StepContext, Usage, Verdict


def draft(context: StepContext[str]) -> str:
    params = {"repeat": 0, "attempt": context.attempt}
    return str(
        context.model.call(
            model="m",
            prompt=context.input,
            params=params,
            perform=lambda: ("a draft", Usage(input_tokens=10, output_tokens=3, cost_usd=0.001)),
        )
    )


def shout(context: StepContext[str]) -> str:
    return context.output("draft", str).upper()


settings = RunSettings(Path("runs"), ModelCache(Path("cache")), budget=Budget(6, 0.25))
pipeline = Pipeline(
    "demo",
    [
        Step(
            "draft",
            draft,
            validator=lambda out, _: Verdict.passed() if out else Verdict.failed("empty"),
        ),
        Step("shout", shout),
    ],
    finish=lambda outcome: outcome.outputs.get("shout", "failed"),
    settings=settings,
)
run = pipeline.run("hello", trace_id="demo-1")  # run.result, run.trace_id, run.status
```

Writes `runs/demo-1.jsonl`. Set `replay=True` in `RunSettings` to serve everything from the
cache; a missing entry ends the run with `REPLAY_MISS`.
