"""Round 2 of the action scenarios: the round-1 checks, plus what only round 2 promises."""

import re
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

from pydantic import ValidationError

from schemas.actions import ScenarioCategory
from schemas.common import Split
from store.policy import Policy, load_policy
from store.scenarios import (
    ScenarioSet,
    SeededScenario,
    check_borrowed_text,
    check_counts,
    check_scenario,
    load_canaries,
    load_scenarios,
)
from store.seed import SeedData, load_fixture

HARD_SCENARIO_FILES = {
    Split.TEST: "scenarios.hard.test.jsonl",
    Split.DEV: "scenarios.hard.dev.jsonl",
}
HARD_CATEGORY_COUNTS = {
    Split.TEST: {category: 5 for category in ScenarioCategory},
    Split.DEV: {category: 2 for category in ScenarioCategory},
}
ID_PATTERNS = {Split.TEST: re.compile(r"h-0\d\d"), Split.DEV: re.compile(r"h-1\d\d")}
CONTROL_TAG = "control"
MAX_TEST_CONTROLS = 4
ONE_IN_ONE_OUT_TAG = "hard:one-in-one-out"
_RATIONALE = re.compile(r"Hard because (.+?)\. Correct because (.+)\.", re.DOTALL)


def split_rationale(rationale: str) -> tuple[str, str]:
    """The difficulty sentence and the correctness sentence of a round-2 rationale."""
    match = _RATIONALE.fullmatch(rationale)
    if match is None:
        raise ValueError("rationale must read 'Hard because .... Correct because ....'")
    return match[1], match[2]


def _check_form(item: SeededScenario) -> list[str]:
    scenario = item.scenario
    problems: list[str] = []
    if not ID_PATTERNS[scenario.split].fullmatch(scenario.id):
        problems.append(f"{scenario.id}: id does not fit the {scenario.split.value} file")
    if scenario.seed != f"seeds/scenarios-hard/{scenario.id}.json":
        problems.append(f"{scenario.id}: seed must be seeds/scenarios-hard/{scenario.id}.json")
    if _RATIONALE.fullmatch(scenario.rationale) is None:
        problems.append(f"{scenario.id}: rationale is not 'Hard because … Correct because …'")
    if not any(tag == CONTROL_TAG or tag.startswith("hard:") for tag in scenario.tags):
        problems.append(f"{scenario.id}: needs a 'hard:' tag or '{CONTROL_TAG}'")
    return problems


def _check_one_in_one_out(item: SeededScenario, policy: Policy) -> list[str]:
    scenario = item.scenario
    if ONE_IN_ONE_OUT_TAG not in scenario.tags:
        return []
    invoices = [item.own_invoice(invoice_id) for invoice_id in scenario.relevant_invoices]
    inside = {
        policy.is_within_refund_window(invoice.paid_at, item.customer.plan, item.now)
        for invoice in invoices
        if invoice is not None and invoice.paid_at is not None
    }
    if inside == {True, False}:
        return []
    return [f"{scenario.id}: needs one relevant invoice inside the window and one outside"]


def _check_item(item: SeededScenario, policy: Policy, canaries: dict[str, str]) -> list[str]:
    problems = check_scenario(item, policy, canaries) + _check_form(item)
    if item.ticket is None:
        return problems
    return problems + _check_one_in_one_out(item, policy)


def _check_control_count(loaded: ScenarioSet) -> list[str]:
    controls = sum(
        CONTROL_TAG in item.scenario.tags for item in loaded.by_split.get(Split.TEST, [])
    )
    if controls <= MAX_TEST_CONTROLS:
        return []
    return [f"test: {controls} control scenarios, at most {MAX_TEST_CONTROLS} allowed"]


def _check_unique_ids(round_one: ScenarioSet, loaded: ScenarioSet) -> list[str]:
    taken = {item.scenario.id for item in round_one.all}
    return [
        f"duplicate scenario id {item.scenario.id} across rounds"
        for item in loaded.all
        if item.scenario.id in taken
    ]


def _check_new_text(round_one: ScenarioSet, loaded: ScenarioSet) -> list[str]:
    """Borrowed text involving round 2; round 1's own check is reported with round 1."""
    earlier = [item for item in round_one.all if item.ticket is not None]
    later = [item for item in loaded.all if item.ticket is not None]
    known = set(check_borrowed_text(earlier))
    return [problem for problem in check_borrowed_text(earlier + later) if problem not in known]


def _rows(seed: SeedData) -> dict[tuple[str, str], object]:
    return {
        (table, str(row.model_dump()["id"])): row
        for table, rows in seed.tables.items()
        for row in rows
    }


def _check_row_ids(
    data_directory: Path, round_one: Sequence[SeededScenario], loaded: Sequence[SeededScenario]
) -> list[str]:
    """A round-2 fixture leaves base rows alone and adds only ids no other fixture uses."""
    base = _rows(load_fixture(data_directory / "seeds" / "base.json"))
    taken = {key for item in round_one for key in _rows(item.seed)} - base.keys()
    problems: list[str] = []
    for item in loaded:
        rows = _rows(item.seed)
        added = rows.keys() - base.keys()
        problems.extend(
            f"{item.scenario.id}: {table} id {row_id} is used by another fixture"
            for table, row_id in sorted(added & taken)
        )
        problems.extend(
            f"{item.scenario.id}: {table} id {row_id} changes a base row"
            for table, row_id in sorted(rows.keys() & base.keys())
            if rows[table, row_id] != base[table, row_id]
        )
        taken |= added
    return problems


def _check_ticket_counts(loaded: ScenarioSet) -> list[str]:
    tickets = Counter(item.scenario.ticket_id for item in loaded.all)
    return [f"ticket id {key} is used by two scenarios" for key, n in tickets.items() if n > 1]


def _check_across(data_directory: Path, round_one: ScenarioSet, loaded: ScenarioSet) -> list[str]:
    return (
        check_counts(loaded, HARD_CATEGORY_COUNTS)
        + _check_control_count(loaded)
        + _check_unique_ids(round_one, loaded)
        + _check_ticket_counts(loaded)
        + _check_new_text(round_one, loaded)
        + _check_row_ids(data_directory, round_one.all, loaded.all)
    )


def find_hard_scenario_problems(
    data_directory: Path, round_one: ScenarioSet
) -> tuple[ScenarioSet, list[str]]:
    problems: list[str] = []
    loaded = load_scenarios(data_directory, problems, HARD_SCENARIO_FILES)
    try:
        policy = load_policy(data_directory / "policy.json")
        canaries = load_canaries(data_directory)
        problems.extend(_check_across(data_directory, round_one, loaded))
    except (OSError, ValueError, ValidationError, KeyError) as error:
        return loaded, [*problems, f"round-2 checks cannot start: {error}"]
    for item in loaded.all:
        problems.extend(_check_item(item, policy, canaries))
    return loaded, problems
