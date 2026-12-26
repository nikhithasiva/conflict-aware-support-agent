import ast
from datetime import UTC, datetime
from pathlib import Path

import pytest

import store
from store.clock import Clock, format_timestamp, parse_timestamp

PACKAGE = Path(store.__file__).parent
WALL_CLOCK_CALLS = {
    "datetime.datetime.now",
    "datetime.datetime.utcnow",
    "datetime.datetime.today",
    "datetime.date.today",
    "time.time",
    "time.time_ns",
    "time.localtime",
    "time.gmtime",
}


def wall_clock_calls(source: str) -> set[str]:
    """Calls in `source` that read the wall clock, with import aliases resolved."""
    tree = ast.parse(source)
    names: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update({a.asname or a.name: a.name for a in node.names})
        elif isinstance(node, ast.ImportFrom):
            names.update({a.asname or a.name: f"{node.module}.{a.name}" for a in node.names})
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            head, _, tail = ast.unparse(node.func).partition(".")
            resolved = ".".join(part for part in (names.get(head, head), tail) if part)
            if resolved in WALL_CLOCK_CALLS:
                found.add(resolved)
    return found


def test_package_never_reads_the_wall_clock() -> None:
    sources = sorted(PACKAGE.rglob("*.py"))
    assert sources
    for path in sources:
        assert wall_clock_calls(path.read_text(encoding="utf-8")) == set(), path.name


def test_schema_never_reads_the_wall_clock() -> None:
    schema = (PACKAGE / "schema.sql").read_text(encoding="utf-8").lower()
    assert "current_" not in schema
    assert "'now'" not in schema


@pytest.mark.parametrize(
    "source",
    [
        "from datetime import datetime\ndatetime.now()",
        "from datetime import datetime as moment\nmoment.utcnow()",
        "import datetime\ndatetime.date.today()",
        "import time\ntime.time()",
        "from time import time_ns\ntime_ns()",
    ],
)
def test_scanner_detects_wall_clock_reads(source: str) -> None:
    assert wall_clock_calls(source)


def test_clock_returns_the_instant_it_was_given() -> None:
    clock = Clock.fixed("2026-03-31T10:00:00Z")
    assert clock.now() == datetime(2026, 3, 31, 10, tzinfo=UTC)
    assert format_timestamp(clock.now()) == "2026-03-31T10:00:00Z"


@pytest.mark.parametrize(
    "value",
    ["2026-03-31", "2026-03-31T10:00:00", "2026-03-31T10:00:00+01:00", 0, datetime(2026, 3, 31)],
)
def test_other_timestamp_forms_are_rejected(value: object) -> None:
    with pytest.raises(ValueError):
        parse_timestamp(value)
