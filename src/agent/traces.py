"""Gathers a run's per-turn and per-check trace files into one file named by the run."""

from collections.abc import Sequence
from pathlib import Path

from harness import TraceEvent


def merge_traces(traces_dir: Path, run_id: str, part_ids: Sequence[str]) -> None:
    """Write `{run_id}.jsonl` from the parts, in order, and remove them.

    Each event takes the run's trace id; the part it came from prefixes its step name, as in
    `t0.round-1` or `check1.retrieve`.
    """
    lines: list[str] = []
    for part_id in part_ids:
        path = traces_dir / f"{part_id}.jsonl"
        if not path.is_file():
            continue
        label = part_id.removeprefix(f"{run_id}-")
        for line in path.read_text(encoding="utf-8").splitlines():
            event = TraceEvent.model_validate_json(line)
            renamed = event.model_copy(update={"trace_id": run_id, "step": f"{label}.{event.step}"})
            lines.append(renamed.model_dump_json())
        path.unlink()
    traces_dir.mkdir(parents=True, exist_ok=True)
    content = "".join(f"{line}\n" for line in lines)
    (traces_dir / f"{run_id}.jsonl").write_text(content, encoding="utf-8")
