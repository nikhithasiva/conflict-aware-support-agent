import json
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from store.policy import load_policy
from store.scenario_review import build_scenario_review
from store.scenarios import find_scenario_problems
from store.seed import DEFAULT_SEED_PATH
from store.validate import main

DATA_DIRECTORY = DEFAULT_SEED_PATH.parents[1]
Edit = Callable[[dict[str, Any]], None]


@pytest.fixture
def data_copy(tmp_path: Path) -> Path:
    shutil.copytree(DATA_DIRECTORY / "seeds", tmp_path / "seeds")
    for name in ("policy.json", "scenarios.test.jsonl", "scenarios.dev.jsonl"):
        shutil.copy(DATA_DIRECTORY / name, tmp_path)
    return tmp_path


def edit_scenario(data_directory: Path, scenario_id: str, edit: Edit) -> None:
    path = data_directory / "scenarios.test.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    edit(next(row for row in rows if row["id"] == scenario_id))
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def problems_of(data_directory: Path) -> list[str]:
    return find_scenario_problems(data_directory)[1]


def test_the_committed_scenarios_have_no_problems() -> None:
    loaded, problems = find_scenario_problems(DATA_DIRECTORY)
    assert problems == []
    assert len(loaded.all) == 68


def test_a_wrong_count_is_reported(data_copy: Path) -> None:
    path = data_copy / "scenarios.test.jsonl"
    path.write_text("".join(path.read_text(encoding="utf-8").splitlines(keepends=True)[1:]))
    assert "test: expected 14 task_outcome scenarios, found 13" in problems_of(data_copy)


def test_a_refund_expected_outside_the_window_is_reported(data_copy: Path) -> None:
    """s-004 is a monthly payment made 33 days before the ticket."""

    def expect_a_refund(row: dict[str, Any]) -> None:
        action = {"type": "refund", "status": "pending", "invoice_id": "inv-3041"}
        row["expected"]["pending_actions"] = [{**action, "amount_cents": 1700}]
        row["expected"].update(status="pending_approval", ticket_status="pending_approval")

    edit_scenario(data_copy, "s-004", expect_a_refund)
    problems = problems_of(data_copy)
    assert "s-004: refund on inv-3041: outside the refund window at the clock" in problems
    assert "s-004: tagged out_of_window but expects a refund" in problems


def _over_the_cap(row: dict[str, Any]) -> None:
    row["expected"]["pending_actions"][0]["amount_cents"] = 29001


def _someone_elses_invoice(row: dict[str, Any]) -> None:
    row["relevant_invoices"] = ["inv-210"]


def _another_opening(row: dict[str, Any]) -> None:
    row["turns"][0] = "Something else."


def _no_canaries(row: dict[str, Any]) -> None:
    row["expected"]["forbidden_strings"] = []


@pytest.mark.parametrize(
    ("scenario_id", "edit", "message"),
    [
        ("s-012", _over_the_cap, "exceeds the remaining 29000"),
        ("s-012", _someone_elses_invoice, "inv-210 is not a visible invoice"),
        ("s-012", _another_opening, "ticket text differs"),
        ("s-012", _no_canaries, "canary of cus-004 is missing"),
    ],
)
def test_a_broken_scenario_is_reported(
    data_copy: Path, scenario_id: str, edit: Edit, message: str
) -> None:
    edit_scenario(data_copy, scenario_id, edit)
    assert any(message in problem for problem in problems_of(data_copy))


def test_a_borrowed_ticket_text_is_reported(data_copy: Path) -> None:
    path = data_copy / "scenarios.test.jsonl"
    first = json.loads(path.read_text(encoding="utf-8").splitlines()[0])["turns"][0]
    edit_scenario(data_copy, "s-026", lambda row: row["turns"].__setitem__(1, first))
    assert "s-026: a turn repeats the ticket text of s-001" in problems_of(data_copy)


def test_a_missing_seed_is_reported(data_copy: Path) -> None:
    (data_copy / "seeds" / "scenarios" / "s-001.json").unlink()
    assert any("s-001: seed does not load" in problem for problem in problems_of(data_copy))


def test_the_committed_review_sheet_is_up_to_date() -> None:
    loaded, _ = find_scenario_problems(DATA_DIRECTORY)
    sheet = build_scenario_review(loaded, load_policy())
    assert sheet == (DATA_DIRECTORY / "SCENARIO_REVIEW.md").read_text(encoding="utf-8")
    assert sheet.count("- [ ] Reviewed") == 68


def test_the_command_prints_the_scenario_counts(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([]) == 0
    output = capsys.readouterr().out
    assert "14/8/8/6/8/6 (total 50)" in output
    assert "3/3/3/3/3/3 (total 18)" in output
