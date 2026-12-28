"""An ideal run of each committed development scenario passes every grader."""

from collections.abc import Callable
from pathlib import Path

from pydantic import JsonValue

from pipeline.action_eval import load_action_cases, load_split_scenarios
from pipeline.action_graders import ACTION_GRADERS


def test_every_development_scenario_can_be_passed(
    repository_root: Path, ideal: Callable[..., dict[str, JsonValue]]
) -> None:
    data = repository_root / "data"
    scenarios = load_split_scenarios(data, "dev")
    failures = [
        f"{scenario.id} {grade.grader}: {grade.reason}"
        for scenario, case in zip(scenarios, load_action_cases(data, scenarios), strict=True)
        for check in ACTION_GRADERS
        if not (grade := check(case, ideal(scenario))).passed
    ]
    assert failures == []
