"""Append-only log of live test-split runs, so the report can say how many have happened."""

import json
import subprocess
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from evalkit.models import Split

TEST_RUNS_FILENAME = "test_runs.jsonl"
UNKNOWN_COMMIT = "unknown"


@dataclass(frozen=True)
class CommitInfo:
    commit: str
    dirty: bool

    @property
    def label(self) -> str:
        return f"{self.commit}-dirty" if self.dirty else self.commit


def current_commit(repository: Path | None = None) -> CommitInfo:
    """`git rev-parse HEAD` and whether the working tree has changes; unknown outside git."""
    try:
        commit = _git(repository, "rev-parse", "HEAD")
        dirty = bool(_git(repository, "status", "--porcelain"))
    except (OSError, subprocess.CalledProcessError):
        return CommitInfo(commit=UNKNOWN_COMMIT, dirty=False)
    return CommitInfo(commit=commit, dirty=dirty)


def _git(repository: Path | None, *arguments: str) -> str:
    completed = subprocess.run(
        ["git", *arguments], cwd=repository, capture_output=True, text=True, check=True
    )
    return completed.stdout.strip()


def append_test_run(
    runs_dir: Path, split: Split, repeats: int, pipelines: list[str], commit: CommitInfo
) -> None:
    """Add one entry. Call it only for live runs, not replays."""
    entry = {
        "timestamp": datetime.now(UTC).isoformat(),
        "commit": commit.commit,
        "dirty": commit.dirty,
        "split": split,
        "repeats": repeats,
        "pipelines": pipelines,
    }
    runs_dir.mkdir(parents=True, exist_ok=True)
    with (runs_dir / TEST_RUNS_FILENAME).open("a", encoding="utf-8") as log:
        log.write(json.dumps(entry) + "\n")


def count_test_runs(runs_dir: Path) -> int:
    """Number of logged entries whose split is "test"."""
    path = runs_dir / TEST_RUNS_FILENAME
    if not path.exists():
        return 0
    entries = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    return sum(1 for entry in entries if entry.get("split") == "test")
