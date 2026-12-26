import json
import sqlite3
import time
from contextlib import closing
from pathlib import Path

import pytest

from store import repo
from store.db import connect, fresh_copy, fresh_memory_copy
from store.models import TicketStatus
from store.seed import DEFAULT_SEED_PATH, SeedError, load_fixture, main, seed_database

FRESH_COPY_LIMIT_SECONDS = 1.0


def dump(path: Path) -> list[str]:
    with closing(connect(path)) as connection:
        return list(connection.iterdump())


def write_fixture(path: Path, content: dict[str, object]) -> Path:
    path.write_text(json.dumps(content), encoding="utf-8")
    return path


def test_loaded_row_counts_match_the_fixture(seeded: sqlite3.Connection) -> None:
    for table, count in load_fixture(DEFAULT_SEED_PATH).row_counts.items():
        query = f"SELECT COUNT(*) FROM {table}"
        assert seeded.execute(query).fetchone()[0] == count


def test_loading_twice_gives_identical_dumps(tmp_path: Path) -> None:
    for name in ("one.db", "two.db"):
        seed_database(DEFAULT_SEED_PATH, tmp_path / name)
    assert dump(tmp_path / "one.db") == dump(tmp_path / "two.db")


def test_row_order_in_the_file_does_not_change_the_database(tmp_path: Path) -> None:
    fixture = json.loads(DEFAULT_SEED_PATH.read_text(encoding="utf-8"))
    reversed_rows = {table: rows[::-1] for table, rows in fixture.items()}
    seed_database(DEFAULT_SEED_PATH, tmp_path / "one.db")
    seed_database(write_fixture(tmp_path / "r.json", reversed_rows), tmp_path / "two.db")
    assert dump(tmp_path / "one.db") == dump(tmp_path / "two.db")


def test_extends_overrides_and_adds_rows_by_id(tmp_path: Path) -> None:
    write_fixture(tmp_path / "base.json", json.loads(DEFAULT_SEED_PATH.read_text()))
    scenario = write_fixture(
        tmp_path / "scenario.json",
        {
            "extends": "base.json",
            "invoices": [{"id": "inv-204", "paid_at": "2026-03-01T00:00:00Z"}],
            "tickets": [
                {
                    "id": "tk-900",
                    "customer_id": "cus-002",
                    "text": "Refund please.",
                    "category": "refunds",
                    "status": "open",
                    "created_at": "2026-03-31T10:00:00Z",
                }
            ],
        },
    )
    base, merged = load_fixture(DEFAULT_SEED_PATH), load_fixture(scenario)
    invoice = next(row for row in merged.invoices if row.id == "inv-204")
    assert invoice.paid_at is not None and invoice.paid_at.day == 1
    assert invoice.amount_cents == 46800
    assert len(merged.invoices) == len(base.invoices)
    assert len(merged.tickets) == len(base.tickets) + 1
    assert next(t for t in merged.tickets if t.id == "tk-900").status is TicketStatus.OPEN


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ({"extends": "bad.json"}, "cycle"),
        ({"invoices": [{"amount_cents": 1}]}, "string id"),
        ({"customers": [{"id": "c"}, {"id": "c"}]}, "twice"),
        ({"customers": [{"id": "c"}]}, "validation error"),
        ({"surprise": []}, "surprise"),
    ],
)
def test_bad_fixtures_are_rejected(
    tmp_path: Path, content: dict[str, object], message: str
) -> None:
    with pytest.raises(SeedError, match=message):
        load_fixture(write_fixture(tmp_path / "bad.json", content))


def test_a_failed_build_keeps_the_existing_database(tmp_path: Path, seed_file: Path) -> None:
    before = dump(seed_file)
    orphan = {
        "refunds": [
            {
                "id": "r",
                "invoice_id": "missing",
                "amount_cents": 1,
                "status": "completed",
                "created_at": "2026-01-01T00:00:00Z",
            }
        ]
    }
    with pytest.raises(SeedError, match="constraint"):
        seed_database(write_fixture(tmp_path / "orphan.json", orphan), seed_file)
    assert dump(seed_file) == before
    assert not list(tmp_path.glob("*.partial"))


def test_command_builds_the_database(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--out", str(tmp_path / "nested" / "out.db")]) == 0
    assert (tmp_path / "nested" / "out.db").is_file()
    assert "customers: 25" in capsys.readouterr().out


def test_command_reports_a_bad_seed(tmp_path: Path) -> None:
    missing = str(tmp_path / "missing.json")
    assert main(["--seed", missing, "--out", str(tmp_path / "out.db")]) == 1


def test_fresh_copy_is_identical_and_takes_under_a_second(tmp_path: Path, seed_file: Path) -> None:
    started = time.perf_counter()
    copy = fresh_copy(seed_file, tmp_path / "scenario.db")
    elapsed = time.perf_counter() - started
    print(f"fresh copy took {elapsed * 1000:.2f} ms")
    assert elapsed < FRESH_COPY_LIMIT_SECONDS
    assert dump(copy) == dump(seed_file)


def test_fresh_copy_replaces_an_earlier_one(tmp_path: Path, seed_file: Path) -> None:
    copy = fresh_copy(seed_file, tmp_path / "scenario.db")
    with closing(connect(copy)) as connection:
        repo.set_ticket_status(connection, "tk-001", TicketStatus.ESCALATED)
    assert dump(fresh_copy(seed_file, copy)) == dump(seed_file)


def test_fresh_copies_are_independent(tmp_path: Path, seed_file: Path) -> None:
    first = fresh_copy(seed_file, tmp_path / "first.db")
    with closing(fresh_memory_copy(seed_file)) as second, closing(connect(first)) as connection:
        repo.set_ticket_status(connection, "tk-001", TicketStatus.ESCALATED)
        assert repo.get_ticket(second, "tk-001").status is TicketStatus.OPEN
    with closing(connect(seed_file)) as source:
        assert repo.get_ticket(source, "tk-001").status is TicketStatus.OPEN


def test_fresh_copy_refuses_a_missing_source_or_itself(tmp_path: Path, seed_file: Path) -> None:
    with pytest.raises(sqlite3.OperationalError):
        fresh_copy(tmp_path / "missing.db", tmp_path / "copy.db")
    assert not (tmp_path / "missing.db").exists()
    with pytest.raises(ValueError, match="other than its source"):
        fresh_copy(seed_file, seed_file)
