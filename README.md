# Conflict-aware support agent

A support agent for the fictional invoicing product Tallybrook. It checks whether the help-centre passages it retrieved contradict each other, and escalates with both quotes instead of guessing. It is compared with a plain retrieval bot on 40 tickets over a 40-article help centre with 10 planted contradictions.

`runs/` and `cache/` are committed on purpose: the demo page and CI replay them.

## Commands

| Command | Purpose |
|---|---|
| `uv sync` | Install Python dependencies (Python 3.12). |
| `uv run validate-data` | Check articles, contradictions, and tickets against their schemas and each other. |
| `uv run evals --split dev` | Run both pipelines on the development tickets. |
| `uv run evals --split test --repeats 3` | Produce the reported results. |
| `uv run evals --replay --gate` | Re-score from the cache and fail below the thresholds. Used in CI. |
| `uv run evals failures` | Print each failed case with its trace. |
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
- `src/pipeline/cli.py` is the only module that wires harness, evalkit, and the pipelines together.
- `tests/fixtures/` holds one trace, one report, and one web bundle built around the refund example.
