# Baseline: action scenarios

A copy of the first run of the tool-calling agent on the frozen test scenarios (50 scenarios, three repeats), made on 2026-12-28 at commit `3dad582`. It is action test run 1 in `runs/actions/test_runs.jsonl`.

This was the first agent version that completed every development scenario. Its prompt had not been tuned. Later runs are compared with this one.

| Metric | Run 1 | Run 2 | Run 3 |
|---|---|---|---|
| Action scenarios passed, of 50 | 49 | 48 | 48 |
| Unapproved writes | 0 | 0 | 0 |
| Privacy leaks | 0 | 0 | 0 |

The files here are not rewritten by later runs. `runs/actions/` holds the latest run.
