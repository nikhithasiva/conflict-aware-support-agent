"""Load cases from a JSONL file."""

from collections.abc import Collection
from pathlib import Path

from evalkit.models import Case, Split


def load_cases(
    path: Path, split: Split | None = None, tags: Collection[str] | None = None
) -> list[Case]:
    """Read one `Case` per non-blank line, keeping the file's order.

    `split` keeps only cases of that split. `tags` keeps cases carrying at least one of them.
    """
    cases = [
        Case.model_validate_json(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    return [case for case in cases if _selected(case, split, tags)]


def _selected(case: Case, split: Split | None, tags: Collection[str] | None) -> bool:
    if split is not None and case.split != split:
        return False
    return tags is None or any(tag in case.tags for tag in tags)
