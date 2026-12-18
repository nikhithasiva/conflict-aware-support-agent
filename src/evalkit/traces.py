"""Read trace files (`{traces_dir}/{trace_id}.jsonl`) as plain JSON lines."""

import json
from pathlib import Path

from evalkit.jsonutil import JsonObject


def trace_path(traces_dir: Path, trace_id: str) -> Path:
    return traces_dir / f"{trace_id}.jsonl"


def read_trace(path: Path) -> list[JsonObject]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def trace_totals(path: Path) -> tuple[float, float]:
    """(total cost_usd, total duration_ms) over the lines of one trace."""
    events = read_trace(path)
    return (_sum_field(events, "cost_usd"), _sum_field(events, "duration_ms"))


def _sum_field(events: list[JsonObject], key: str) -> float:
    return sum(float(value) for event in events if isinstance(value := event.get(key), int | float))
