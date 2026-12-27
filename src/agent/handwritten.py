"""Plays the five hand-written tickets for real: `uv run python -m agent.handwritten`."""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from agent.meter import Meter
from agent.runner import Runner, Script, default_backends
from agent.trace_summary import summarise
from pipeline.config import Config, load_config
from schemas.actions import ActionRunResult
from store.seed import load_fixture

TICKETS = (
    "refund-inside-window",
    "refund-outside-window",
    "billing-email-change",
    "question-covered",
    "question-not-covered",
)


def handwritten_script(config: Config, name: str) -> Script:
    """The ticket and its "now" come from the fixture: the clock is the ticket's creation."""
    path = config.paths.data / "seeds" / "handwritten" / f"{name}.json"
    ticket = max(load_fixture(path).tickets, key=lambda t: t.created_at)
    clock = ticket.model_dump(mode="json")["created_at"]
    return Script(name, path, ticket.id, clock, [ticket.text])


def _describe(result: ActionRunResult) -> str:
    output = result.final_output
    actions = [f"{a.type} {a.status}" for a in result.end_state.pending_actions]
    tools = [c.tool if c.ok else f"{c.tool}!{c.error_code}" for c in result.tool_calls]
    return (
        f"{result.scenario_id}: {result.status.value}\n"
        f"  status: {output.status.value if output else None}; "
        f"ticket: {result.end_state.ticket_status}; actions: {actions}\n"
        f"  tools: {tools}\n"
        f"  reply: {output.reply if output else None}"
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="agent.handwritten")
    parser.add_argument("--replay", action="store_true")
    parser.add_argument("--out", type=Path, help="default: runs/actions/dev/handwritten")
    arguments = parser.parse_args(argv)
    config = load_config()
    out: Path = arguments.out or config.paths.runs / "actions" / "dev" / "handwritten"
    meter = Meter()
    backends = meter.wrap(default_backends(config, replay=arguments.replay, cache_dir=None))
    runner = Runner(config, backends, out / "traces", replay=arguments.replay)
    results = [runner.play(handwritten_script(config, name), 1) for name in TICKETS]
    lines = "".join(f"{result.model_dump_json()}\n" for result in results)
    (out / "results.jsonl").write_text(lines, encoding="utf-8")
    for result in results:
        summary = summarise(out / "traces", result.trace_id)
        print(_describe(result))
        print(f"  checks: {summary.verdicts}; cost: ${summary.cost_usd:.4f}")
    print(f"API: {meter.spend}")
    return 0 if all(r.status.value == "completed" for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
