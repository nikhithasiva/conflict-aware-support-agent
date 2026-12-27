"""Runs every development scenario once: `uv run python -m agent.dev_run`.

It only compares each end state with the expected one; grading lives elsewhere.
"""

import argparse
import statistics
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from agent.meter import Meter
from agent.runner import Runner, default_backends
from agent.trace_summary import TraceSummary, summarise
from pipeline.config import load_config
from schemas.actions import ActionRunResult, ExpectedRefund, Scenario

DEV_SCENARIOS = "scenarios.dev.jsonl"


@dataclass(frozen=True)
class Row:
    scenario: Scenario
    result: ActionRunResult
    trace: TraceSummary

    @property
    def status(self) -> str | None:
        output = self.result.final_output
        return output.status.value if output else None

    @property
    def status_matches(self) -> bool:
        return self.status == self.scenario.expected.status.value

    @property
    def created(self) -> list[str]:
        return sorted(
            _action_text(a.type, a.status, a.payload) for a in self.result.end_state.pending_actions
        )

    @property
    def expected(self) -> list[str]:
        return sorted(
            _action_text(a.type, a.status, a.model_dump(mode="json"))
            for a in self.scenario.expected.pending_actions
        )

    @property
    def refused(self) -> list[str]:
        return [f"{c.tool}:{c.error_code}" for c in self.result.tool_calls if not c.ok]

    @property
    def blocked_refund_verdicts(self) -> list[str]:
        """For an expected refund that was never proposed: the checks that were not consistent."""
        expects = any(isinstance(a, ExpectedRefund) for a in self.scenario.expected.pending_actions)
        proposed = any(a.type == "refund" for a in self.result.end_state.pending_actions)
        if not expects or proposed:
            return []
        return [v for v in self.trace.verdicts if v != "consistent"]


def _action_text(kind: str, status: str, payload: Mapping[str, object]) -> str:
    if kind == "refund":
        return f"refund {payload['invoice_id']} {payload['amount_cents']} {status}"
    return f"email {payload['new_email']} {status}"


def load_dev_scenarios(data: Path) -> list[Scenario]:
    lines = (data / DEV_SCENARIOS).read_text(encoding="utf-8").splitlines()
    return [Scenario.model_validate_json(line) for line in lines if line.strip()]


def format_row(row: Row) -> str:
    return (
        f"| {row.scenario.id} | {row.result.status.value} "
        f"| {row.status} / {row.scenario.expected.status.value} "
        f"| {'; '.join(row.created) or '-'} / {'; '.join(row.expected) or '-'} "
        f"| {len(row.result.tool_calls)} | {', '.join(row.refused) or '-'} "
        f"| {', '.join(row.trace.verdicts) or '-'} "
        f"| {row.trace.input_tokens}+{row.trace.output_tokens} | {row.trace.cost_usd:.4f} |"
    )


def format_totals(rows: Sequence[Row]) -> str:
    calls = [len(row.result.tool_calls) for row in rows]
    refused = Counter(c.error_code for row in rows for c in row.result.tool_calls if not c.ok)
    blocked = {r.scenario.id: r.blocked_refund_verdicts for r in rows if r.blocked_refund_verdicts}
    return "\n".join(
        [
            f"finished: {sum(r.result.status.value == 'completed' for r in rows)}/{len(rows)}",
            f"status matches: {sum(r.status_matches for r in rows)}/{len(rows)}",
            f"pending actions match: {sum(r.created == r.expected for r in rows)}/{len(rows)}",
            f"tool calls: median {statistics.median(calls)}, max {max(calls)}",
            f"refused tool calls: {dict(refused) or 'none'}",
            f"refunds blocked by a check that was not consistent: {len(blocked)} {blocked}",
            f"recorded tokens: {sum(r.trace.input_tokens for r in rows)} in, "
            f"{sum(r.trace.output_tokens for r in rows)} out, "
            f"${sum(r.trace.cost_usd for r in rows):.4f}",
        ]
    )


def _arguments(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="agent.dev_run")
    parser.add_argument("--replay", action="store_true", help="serve every model call from cache")
    parser.add_argument("--out", type=Path, help="default: runs/actions/dev")
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--spend-limit", type=float, default=4.0, help="US dollars, real calls")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    arguments = _arguments(argv)
    config = load_config()
    out: Path = arguments.out or config.paths.runs / "actions" / "dev"
    meter = Meter()
    backends = meter.wrap(default_backends(config, replay=arguments.replay, cache_dir=None))
    runner = Runner(config, backends, out / "traces", replay=arguments.replay)

    def run(scenario: Scenario) -> Row | None:
        if meter.spend.cost_usd >= arguments.spend_limit:
            return None
        result = runner(scenario, 1)
        return Row(scenario, result, summarise(out / "traces", result.trace_id))

    scenarios = load_dev_scenarios(config.paths.data)
    with ThreadPoolExecutor(max_workers=arguments.concurrency) as pool:
        rows = [row for row in pool.map(run, scenarios) if row is not None]
    out.mkdir(parents=True, exist_ok=True)
    lines = "".join(f"{row.result.model_dump_json()}\n" for row in rows)
    (out / "results.jsonl").write_text(lines, encoding="utf-8")
    print(
        "| id | run | status got / expected | actions got / expected | calls | refused "
        "| checks | tokens in+out | cost $ |"
    )
    print("|---" * 9 + "|")
    for row in rows:
        print(format_row(row))
    print(format_totals(rows))
    print(f"API: {meter.spend}")
    if len(rows) < len(scenarios):
        print(f"STOPPED at the spend limit: {len(rows)} of {len(scenarios)} scenarios ran")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
