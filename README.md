# Conflict-aware support agent

A support agent for the fictional invoicing product Tallybrook. It checks whether the help-centre passages it retrieved contradict each other, and escalates with both quotes instead of guessing. It is compared with a plain retrieval bot on 40 tickets over a 40-article help centre with 10 planted contradictions.

`runs/` and `cache/` are committed on purpose: the demo page and CI replay them.

## Results (Phase 1)

The conflict-aware agent caught 6 of the 10 planted contradictions in each of three runs, with 0, 0 and 1 clean tickets escalated as a conflict by mistake, out of 26. Every miss was a retrieval miss: the check caught all 6 contradictions whose two conflicting sentences were both among the six retrieved passages.

This is one test run of three repeats over 40 frozen test tickets. The numbers are counts per repeat (runs 1, 2, 3). The full report is in `runs/report.md`.

| Metric | Out of | Plain bot | Conflict-aware agent |
|---|---|---|---|
| Contradictions caught | 10 | 0, 0, 0 | 6, 6, 6 |
| Both sides retrieved (any passage of each article) | 10 | 8, 8, 8 | 8, 8, 8 |
| Both quoted sentences retrieved (diagnostic) | 10 | 6, 6, 6 | 6, 6, 6 |
| False escalations | 26 | 0, 0, 0 | 0, 0, 1 |
| False escalations on near-conflicts | 6 | 0, 0, 0 | 0, 0, 0 |
| Correct answers | 26 | 24, 24, 24 | 23, 23, 22 |
| No-coverage handled | 4 | 4, 4, 4 | 4, 4, 4 |
| Routing accuracy | 40 | 31, 29, 30 | 31, 29, 30 |
| Quotes verbatim (diagnostic) | 40 | 40, 40, 40 | 40, 40, 40 |
| Median latency per ticket | | 4.5 s | 6.4 s |
| Median notional cost per ticket | | $0.0074 | $0.0147 |

### How to read these numbers

- **The plain bot's 0 of 10 is by construction.** It has no way to escalate as a conflict. It was not blind to the contradictions: by a string match on the planted values, its reply stated both conflicting values on 6, 5 and 5 of the 10 conflict tickets, and still answered. In at least one case it told the customer which article to trust.
- **Retrieval set the ceiling.** The four missed contradictions were the same in every run. In two, the second article was not retrieved. In two, the right article was retrieved but not the section holding the conflicting sentence. "Both sides retrieved" counts those two as retrieved, which is why the stricter diagnostic row was added after the run.
- **The agent wrongly escalated three clean tickets as "no coverage"** in every run. These are not counted as false escalations, which covers conflict escalations only, but they are why its correct answers trail the plain bot's.
- **Routing accuracy is 29 to 31 of 40**, against 12 of 12 on the development tickets. The cause has not been investigated.
- **Cost is notional.** Chat calls ran through the Claude Code CLI on a subscription, so the cost column is the figure the CLI reports per call, not money charged.

### What limits these results

- **The same person planted the contradictions and built the agent.** The contradictions were written to be findable, and real ones are subtler.
- **The groups are small.** Ten conflict tickets and six near-conflict tickets move a lot on one result, so the report gives counts and no percentages.
- **The gate was lowered after the run.** It required 8 of 10 contradictions caught before the first test run. The run measured 6, and the gate is now 6 so CI guards against regression. It is not evidence that 6 is good enough.
- **One planted contradiction was moved before the run.** The refund-window contradiction was replaced by one about password reset links, and the test data was reviewed and frozen again. See `data/CHANGELOG.md`.
- **Retrieval was compared on the development split after the run.** Five alternative retrieval methods were tried on the 12 development tickets, by someone who had seen which test tickets failed. None beat the baseline, the baseline was kept, and no second test run was made.
- **The prompts were not tuned.** The first version of each prompt is the one that was run.

The test data is frozen at the git tag `test-data-frozen-v2`. Every live run on the test split is logged in `runs/test_runs.jsonl` with its commit hash, and the report shows the count: 1.

## MCP server (Phase 2)

`uv run seed-db`, then `uv run mcp-server` serves 13 help-desk tools over stdio: eight read-only, three direct writes, and two proposals (refund, billing email change) that wait for a supervisor. Approving and rejecting are backend functions, not tools. The server enforces ticket scope, the refund cap, a consistent policy check before a refund, idempotency keys and an audit row per call. It does not enforce the refund window: that is the agent's job, and the evals measure it.

`check_policy` calls the Anthropic API, so it needs `ANTHROPIC_API_KEY` in `.env` (git-ignored); the other tools need no key. To connect Claude Code: `claude mcp add tallybrook -- uv --directory <this repository> run mcp-server`.

## Commands

| Command | Purpose |
|---|---|
| `uv sync` | Install Python dependencies (Python 3.12). |
| `uv run validate-data` | Check articles, contradictions, tickets, the policy file and database seeds against their schemas and each other. |
| `uv run seed-db` | Build the database from a seed fixture (`--seed`, `--out`). |
| `uv run evals --split dev` | Run both pipelines on the development tickets. |
| `uv run evals --split test --repeats 3` | Produce the reported results. |
| `uv run evals --replay --gate` | Re-score from the cache and fail below the thresholds. Used in CI. |
| `uv run evals failures` | Print each failed case with its trace. |
| `uv run evals --suite actions --split dev` | Score the agent on the development action scenarios (exits 2 until an agent is registered). |
| `uv run evals --suite all --split test --repeats 3` | Run the answer and action suites on the test split. |
| `uv run evals failures --suite actions` | Print each failed action scenario with its trace. |
| `uv run mcp-server` | Serve the help-desk tools over MCP stdio (`--database`, `--now 2026-03-20T10:00:00Z` to pin the clock). |
| `uv run evals retrieval --split dev` | Dev only: report whether the expected articles are in the top 6 for each ticket. |
| `uv run export-web` | Build `web/public/data/bundle.json` from the finished test-split run in `runs/`. |
| `uv run pytest` | Run the unit tests. |
| `uv run export-schemas` | Write the JSON Schema the page's types are generated from (`web/schemas/`). |
| `pnpm --dir web gen:types` | Generate TypeScript types from `web/schemas/` into `web/src/types/`. |
| `pnpm --dir web dev` | Run the demo page locally. |
| `pnpm --dir web build` | Build the static page. |

## Layout

- `src/harness/` and `src/evalkit/` import nothing else from this repository (enforced by a test).
- `src/schemas/` holds the pydantic contracts. Only WP0 edits them.
- `src/store/` is the SQLite data layer for the acting half: schema, queries, seed loader and the true refund policy. Seeds are in `data/seeds/`.
- `src/mcp_server/` holds the tools (`service.py`, usable in-process), approvals, and the MCP server over them.
- `src/pipeline/cli.py` is the only module that wires harness, evalkit, and the answer pipelines together.
- `tests/fixtures/` holds one trace, one report, and one web bundle built around the refund example.
