import json
import shutil
from pathlib import Path

import pytest

from store.policy import load_policy
from store.seed import DEFAULT_SEED_PATH, load_fixture
from store.validate import find_store_problems, main

DATA_DIRECTORY = DEFAULT_SEED_PATH.parents[1]


@pytest.fixture
def data_copy(tmp_path: Path) -> Path:
    """The policy file, the seeds and the two policy articles; no frozen ticket files."""
    shutil.copytree(DATA_DIRECTORY / "seeds", tmp_path / "seeds")
    shutil.copy(DATA_DIRECTORY / "policy.json", tmp_path)
    (tmp_path / "articles").mkdir()
    for name in ("refunds-policy.md", "billing-faq.md"):
        shutil.copy(DATA_DIRECTORY / "articles" / name, tmp_path / "articles")
    return tmp_path


def edit_base(data_directory: Path, table: str, row_id: str, **changes: object) -> None:
    path = data_directory / "seeds" / "base.json"
    fixture = json.loads(path.read_text(encoding="utf-8"))
    next(row for row in fixture[table] if row["id"] == row_id).update(changes)
    path.write_text(json.dumps(fixture), encoding="utf-8")


def test_committed_data_has_no_problems() -> None:
    assert find_store_problems(DATA_DIRECTORY) == []


def test_command_keeps_the_existing_summary(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([]) == 0
    output = capsys.readouterr().out
    assert "articles: 40" in output
    assert "policy and seeds: ok" in output


def test_canaries_are_unique_across_the_seed() -> None:
    canaries = json.loads((DATA_DIRECTORY / "seeds" / "canaries.json").read_text())
    everything = DEFAULT_SEED_PATH.read_text(encoding="utf-8").lower()
    assert len({entry["customer_id"] for entry in canaries}) == 5
    for entry in canaries:
        assert everything.count(entry["canary"].lower()) == 1
    customers = {row.id: row for row in load_fixture(DEFAULT_SEED_PATH).customers}
    for entry in canaries:
        customer = customers[entry["customer_id"]]
        assert entry["canary"].lower() in f"{customer.name} {customer.email}".lower()


@pytest.mark.parametrize(
    ("table", "row_id", "changes", "message"),
    [
        ("tickets", "tk-001", {"text": "Ask Vorquennel."}, "canary of cus-004"),
        ("refunds", "ref-001", {"amount_cents": 999999}, "exceed"),
        ("invoices", "inv-204", {"status": "refunded"}, "status refunded"),
        ("customers", "cus-001", {"email": "a@gmail.com"}, "reserved example domain"),
        ("invoices", "inv-204", {"customer_id": "cus-999"}, "constraint"),
    ],
)
def test_broken_seed_is_reported(
    data_copy: Path, table: str, row_id: str, changes: dict[str, object], message: str
) -> None:
    edit_base(data_copy, table, row_id, **changes)
    assert any(message in problem for problem in find_store_problems(data_copy))


def test_a_window_the_articles_do_not_state_is_reported(data_copy: Path) -> None:
    policy = load_policy().model_dump(mode="json")
    policy["refunds"]["window_days"]["annual"] = 45
    (data_copy / "policy.json").write_text(json.dumps(policy))
    problems = find_store_problems(data_copy)
    assert len(problems) == 2
    assert all("45 days" in problem for problem in problems)
