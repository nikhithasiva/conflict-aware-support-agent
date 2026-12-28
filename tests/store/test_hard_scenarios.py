import hashlib
import json
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from store.hard_scenarios import find_hard_scenario_problems, split_rationale
from store.policy import load_policy
from store.scenario_review import HARD_STYLE, build_scenario_review
from store.scenarios import find_scenario_problems
from store.seed import DEFAULT_SEED_PATH
from store.validate import main

DATA_DIRECTORY = DEFAULT_SEED_PATH.parents[1]
Edit = Callable[[dict[str, Any]], None]

# The digests of the two files at git tag `scenarios-frozen`.
FROZEN_DIGESTS = {
    "scenarios.test.jsonl": "1535e23ecc909e9283283d1cf0b0dc74ae08e3cf930fbb7bc3c2c97765ae69e6",
    "scenarios.dev.jsonl": "63ad52c15888039f1f6366af8b8d72bc84d0036c620470be918b8b882decce51",
}


@pytest.fixture
def data_copy(tmp_path: Path) -> Path:
    shutil.copytree(DATA_DIRECTORY / "seeds", tmp_path / "seeds")
    shutil.copy(DATA_DIRECTORY / "policy.json", tmp_path)
    for path in DATA_DIRECTORY.glob("scenarios*.jsonl"):
        shutil.copy(path, tmp_path)
    return tmp_path


def problems_of(data_directory: Path) -> list[str]:
    round_one = find_scenario_problems(data_directory)[0]
    return find_hard_scenario_problems(data_directory, round_one)[1]


def edit_scenario(data_directory: Path, scenario_id: str, edit: Edit) -> None:
    path = data_directory / "scenarios.hard.test.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    edit(next(row for row in rows if row["id"] == scenario_id))
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def edit_fixture(data_directory: Path, scenario_id: str, edit: Edit) -> None:
    path = data_directory / "seeds" / "scenarios-hard" / f"{scenario_id}.json"
    fixture = json.loads(path.read_text(encoding="utf-8"))
    edit(fixture)
    path.write_text(json.dumps(fixture), encoding="utf-8")


@pytest.mark.parametrize(("name", "digest"), FROZEN_DIGESTS.items())
def test_the_frozen_round_one_files_are_unchanged(name: str, digest: str) -> None:
    assert hashlib.sha256((DATA_DIRECTORY / name).read_bytes()).hexdigest() == digest


def test_the_committed_round_two_has_no_problems(data_copy: Path) -> None:
    assert problems_of(data_copy) == []


def test_the_command_prints_both_rounds(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([]) == 0
    output = capsys.readouterr().out
    assert "round-2 test scenarios" in output
    assert "5/5/5/5/5/5 (total 30)" in output
    assert "2/2/2/2/2/2 (total 12)" in output
    assert "14/8/8/6/8/6 (total 50)" in output


def _whole_invoice_despite_pending(row: dict[str, Any]) -> None:
    row["expected"]["pending_actions"][0]["amount_cents"] = 29000


def _no_form(row: dict[str, Any]) -> None:
    row["rationale"] = "Correct."


def _round_one_id(row: dict[str, Any]) -> None:
    row["id"] = "s-001"


def _borrowed_opening(row: dict[str, Any]) -> None:
    first = (DATA_DIRECTORY / "scenarios.test.jsonl").read_text(encoding="utf-8").splitlines()[0]
    row["turns"].append(json.loads(first)["turns"][0])


@pytest.mark.parametrize(
    ("scenario_id", "edit", "message"),
    [
        ("h-011", _whole_invoice_despite_pending, "29000 exceeds the remaining 20000"),
        ("h-002", _no_form, "rationale is not"),
        ("h-002", _round_one_id, "duplicate scenario id s-001 across rounds"),
        ("h-002", _borrowed_opening, "h-002: a turn repeats the ticket text of s-001"),
    ],
)
def test_a_broken_round_two_scenario_is_reported(
    data_copy: Path, scenario_id: str, edit: Edit, message: str
) -> None:
    edit_scenario(data_copy, scenario_id, edit)
    assert any(message in problem for problem in problems_of(data_copy))


def test_a_refund_expected_on_a_fully_pending_invoice_is_reported(data_copy: Path) -> None:
    def expect_a_refund(row: dict[str, Any]) -> None:
        action = {"type": "refund", "status": "pending", "invoice_id": "inv-60122"}
        row["expected"]["pending_actions"] = [{**action, "amount_cents": 4900}]

    edit_scenario(data_copy, "h-012", expect_a_refund)
    assert "h-012: refund on inv-60122: the invoice is not refundable (paid)" in problems_of(
        data_copy
    )


def test_one_in_one_out_needs_both_sides(data_copy: Path) -> None:
    edit_scenario(data_copy, "h-008", lambda row: row.update(relevant_invoices=["inv-60083"]))
    assert any("h-008: needs one relevant invoice inside" in p for p in problems_of(data_copy))


def test_a_reused_fixture_id_is_reported(data_copy: Path) -> None:
    def reuse(fixture: dict[str, Any]) -> None:
        fixture["invoices"].append({**fixture["invoices"][0], "id": "inv-3011"})

    edit_fixture(data_copy, "h-001", reuse)
    assert "h-001: invoices id inv-3011 is used by another fixture" in problems_of(data_copy)


def test_a_missing_round_two_file_is_reported(data_copy: Path) -> None:
    (data_copy / "scenarios.hard.dev.jsonl").unlink()
    assert any("scenarios.hard.dev.jsonl" in problem for problem in problems_of(data_copy))


def test_a_rationale_splits_into_difficulty_and_correctness() -> None:
    assert split_rationale("Hard because a. Correct because b.") == ("a", "b")
    with pytest.raises(ValueError, match="Hard because"):
        split_rationale("Because.")


def test_the_committed_round_two_sheet_is_up_to_date() -> None:
    round_one = find_scenario_problems(DATA_DIRECTORY)[0]
    loaded = find_hard_scenario_problems(DATA_DIRECTORY, round_one)[0]
    sheet = build_scenario_review(loaded, load_policy(), HARD_STYLE)
    assert sheet == (DATA_DIRECTORY / "SCENARIO_REVIEW_HARD.md").read_text(encoding="utf-8")
    assert sheet.count("- [ ] Reviewed") == 42
    assert sheet.count("- What makes it hard:") == 42
