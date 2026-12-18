"""Per-run results on disk: `{runs_dir}/results/{pipeline}.r{repeat}.jsonl`."""

import json
from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path

from evalkit.runner import RunRecord

RESULTS_DIRECTORY = "results"
_LINE_FIELDS = {"case_id", "result", "trace_id", "grades"}


def results_path(runs_dir: Path, pipeline: str, repeat: int) -> Path:
    return runs_dir / RESULTS_DIRECTORY / f"{pipeline}.r{repeat}.jsonl"


def write_results(records: Iterable[RunRecord], runs_dir: Path) -> list[Path]:
    """Write one file per (pipeline, repeat), one line per case, and return the paths."""
    grouped: dict[tuple[str, int], list[RunRecord]] = defaultdict(list)
    for record in records:
        grouped[(record.pipeline, record.repeat)].append(record)
    paths: list[Path] = []
    for (pipeline, repeat), group in grouped.items():
        path = results_path(runs_dir, pipeline, repeat)
        path.parent.mkdir(parents=True, exist_ok=True)
        lines = [record.model_dump_json(include=_LINE_FIELDS) for record in group]
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        paths.append(path)
    return paths


def read_results(runs_dir: Path) -> list[RunRecord]:
    """Read every results file, ordered by pipeline name then repeat."""
    records: list[RunRecord] = []
    for path in sorted((runs_dir / RESULTS_DIRECTORY).glob("*.jsonl")):
        pipeline, _, repeat_text = path.stem.rpartition(".r")
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                fields = json.loads(line)
                records.append(
                    RunRecord.model_validate(
                        {**fields, "pipeline": pipeline, "repeat": repeat_text}
                    )
                )
    return sorted(records, key=lambda record: (record.pipeline, record.repeat))
