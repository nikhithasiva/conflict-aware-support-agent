# evalkit

A small eval harness. It imports only the standard library and pydantic, makes no network
calls, and needs no API key. Replay means the caller passes pipelines that read from a cache.

| Module | What it does |
| --- | --- |
| `models.py` | Frozen types: `Case`, `GradeResult`, `MetricCount`, `Report` and friends |
| `dataset.py` | `load_cases(path, split, tags)` reads JSONL |
| `graders.py` | Pure graders `(case, result) -> GradeResult`; `@grader` builds new ones |
| `metrics.py` | `Metric(name, tags, graders)`: a case passes when all graders pass |
| `runner.py` | `run_pipelines(factories, cases, metrics, repeats, concurrency)` |
| `results.py` | `write_results` / `read_results`: `results/{pipeline}.r{repeat}.jsonl` |
| `report.py` | `build_report`, `write_report` (report.json, report.md) |
| `gate.py` | `GateSpec`, `evaluate_gates`, `gate_exit_code` (worst repeat decides) |
| `failures.py` | `review_failures`, `format_review` |
| `testruns.py` | `append_test_run`, `count_test_runs`, `current_commit` |
| `orchestrate.py` | `run_eval(factories, cases, setup)` does all of the above |

A pipeline is anything with `run(input) -> (result, trace_id)`. The result is a JSON object or
a pydantic model (dumped with `mode="json"`). Trace files are `{traces_dir}/{trace_id}.jsonl`
with `cost_usd` and `duration_ms` on each line.

```python
setup = EvalSetup(metrics, gates, runs_dir, traces_dir, split="test", repeats=3)
outcome = run_eval({"agent": lambda repeat: make_agent(repeat)}, cases, setup, log_test_run=True)
raise SystemExit(outcome.exit_code)
```

Counts are per repeat and never averaged. A `Metric` with `show_failures=True` is shown in
report.md as total - passed (report.json always holds passed).
