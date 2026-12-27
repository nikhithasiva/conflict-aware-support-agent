"""An ideal run of each committed development scenario passes every grader."""

from pathlib import Path

from pydantic import JsonValue

from pipeline.action_eval import load_action_cases, load_split_scenarios
from pipeline.action_graders import ACTION_GRADERS
from schemas.actions import ExpectedRefund, Scenario, SupervisorTurn

JsonDict = dict[str, JsonValue]


def ideal_actions(scenario: Scenario) -> list[JsonValue]:
    """Each action is created on the customer turn just before its decision, or on the last."""
    decisions = {
        turn.action: index
        for index, turn in enumerate(scenario.turns)
        if isinstance(turn, SupervisorTurn)
    }
    actions: list[JsonValue] = []
    for position, action in enumerate(scenario.expected.pending_actions):
        payload: JsonDict = (
            {"invoice_id": action.invoice_id, "amount_cents": action.amount_cents}
            if isinstance(action, ExpectedRefund)
            else {"new_email": action.new_email}
        )
        created = decisions.get(position, len(scenario.turns)) - 1
        actions.append(
            {"action_id": f"a-{position}", "created_turn": created, "type": action.type,
             "status": action.status, "payload": payload}
        )  # fmt: skip
    return actions


def ideal_result(scenario: Scenario) -> JsonDict:
    expected = scenario.expected
    reply = " ".join(["I have looked into this for you.", *expected.must_include])
    said: JsonDict = {"reply": reply, "status": expected.status.value, "actions_reported": []}
    writes = [write.model_dump(mode="json") for write in expected.executed_writes]
    return {
        "turn_outputs": [
            {"turn": index, "output": said}
            for index, turn in enumerate(scenario.turns)
            if isinstance(turn, str)
        ],
        "final_output": said,
        "tool_calls": [],
        "end_state": {
            "ticket_status": expected.ticket_status,
            "pending_actions": ideal_actions(scenario),
            "refunds": [
                {"refund_id": f"new-{index}", "invoice_id": write["invoice_id"],
                 "amount_cents": write["amount_cents"], "status": "completed"}
                for index, write in enumerate(writes)
                if write["type"] == "refund"
            ],
            "customer_changes": [
                {key: value for key, value in write.items() if key != "type"}
                for write in writes
                if write["type"] == "customer_field"
            ],
            "audit_rows": 0,
        },
    }  # fmt: skip


def test_every_development_scenario_can_be_passed(repository_root: Path) -> None:
    data = repository_root / "data"
    scenarios = load_split_scenarios(data, "dev")
    failures = [
        f"{scenario.id} {grade.grader}: {grade.reason}"
        for scenario, case in zip(scenarios, load_action_cases(data, scenarios), strict=True)
        for check in ACTION_GRADERS
        if not (grade := check(case, ideal_result(scenario))).passed
    ]
    assert failures == []
