import json
import subprocess
from pathlib import Path

from evalkit.testruns import CommitInfo, append_test_run, count_test_runs, current_commit

COMMIT = CommitInfo(commit="abc123", dirty=True)


def test_count_is_zero_without_a_log(tmp_path: Path) -> None:
    assert count_test_runs(tmp_path) == 0


def test_only_test_split_entries_are_counted(tmp_path: Path) -> None:
    append_test_run(tmp_path, "test", 3, ["plain", "agent"], COMMIT)
    append_test_run(tmp_path, "dev", 1, ["agent"], COMMIT)
    append_test_run(tmp_path, "test", 3, ["plain", "agent"], COMMIT)
    assert count_test_runs(tmp_path) == 2


def test_entries_record_commit_split_repeats_and_pipelines(tmp_path: Path) -> None:
    append_test_run(tmp_path, "test", 3, ["plain", "agent"], COMMIT)
    append_test_run(tmp_path, "test", 1, ["agent"], COMMIT)
    lines = (tmp_path / "test_runs.jsonl").read_text().splitlines()
    first = json.loads(lines[0])
    assert (first["commit"], first["dirty"], first["split"]) == ("abc123", True, "test")
    assert (first["repeats"], first["pipelines"]) == (3, ["plain", "agent"])
    assert first["timestamp"]
    assert len(lines) == 2


def test_current_commit_reads_git_head_and_dirty_flag(tmp_path: Path) -> None:
    def git(*arguments: str) -> None:
        subprocess.run(["git", *arguments], cwd=tmp_path, check=True, capture_output=True)

    git("init")
    git("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "--allow-empty", "-m", "x")
    clean = current_commit(tmp_path)
    assert len(clean.commit) == 40
    assert not clean.dirty
    (tmp_path / "new.txt").write_text("change")
    assert current_commit(tmp_path).dirty
    assert current_commit(tmp_path).label == f"{clean.commit}-dirty"


def test_current_commit_outside_a_repository_is_unknown(tmp_path: Path) -> None:
    assert current_commit(tmp_path / "missing").commit == "unknown"
