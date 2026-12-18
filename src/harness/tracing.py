"""JSONL trace files: one file per run, one `TraceEvent` line per step attempt."""

from pathlib import Path
from types import TracebackType
from typing import TextIO

from harness.models import TraceEvent


class TraceWriter:
    """Writes events to `{traces_dir}/{trace_id}.jsonl`, flushing after each line."""

    def __init__(self, traces_dir: Path, trace_id: str) -> None:
        self.path = traces_dir / f"{trace_id}.jsonl"
        self._handle: TextIO | None = None

    def __enter__(self) -> "TraceWriter":
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._handle = self.path.open("w", encoding="utf-8")
        return self

    def __exit__(
        self,
        exception_type: type[BaseException] | None,
        exception: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        if self._handle is not None:
            self._handle.close()
            self._handle = None

    def write(self, event: TraceEvent) -> None:
        if self._handle is None:
            raise RuntimeError("TraceWriter used outside its with block")
        self._handle.write(event.model_dump_json() + "\n")
        self._handle.flush()
