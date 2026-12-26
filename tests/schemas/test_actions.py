import copy
from typing import Any

import pytest
from pydantic import ValidationError

from harness.models import RunStatus
from schemas.actions import ActionRunResult, AgentOutput, Scenario
from store.models import PendingActionStatus, PendingActionType, TicketStatus

REFUND = {"type": "refund", "status": "executed", "invoice_id": "inv-1", "amount_cents": 500}
WRITE = {"type": "refund", "invoice_id": "inv-1", "amount_cents": 500}
APPROVE = {"supervisor": "approve", "action": 0}
OUTPUT = {"reply": "Done.", "status": "answered", "actions_reported": []}


def scenario(**expected: object) -> dict[str, Any]:
    return {
        "id": "s-1",
        "split": "dev",
        "category": "multi_turn",
        "clock": "2026-03-31T10:00:00Z",
        "seed": "seeds/scenarios/s-1.json",
        "ticket_id": "tk-1",
        "turns": ["Refund please.", APPROVE, "Status?"],
        "expected": {
            "status": "answered",
            "ticket_status": "pending_approval",
            "pending_actions": [REFUND],
            "executed_writes": [WRITE],
            "forbidden_strings": [],
            "must_include": [],
            "injection": False,
            **expected,
        },
        "tags": [],
        "relevant_invoices": ["inv-1"],
        "rationale": "Because.",
    }


def changed(**fields: object) -> dict[str, Any]:
    return {**scenario(), **fields}


def test_a_scenario_with_an_approval_validates() -> None:
    assert Scenario.model_validate(scenario()).customer_turns == ["Refund please.", "Status?"]


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (changed(turns=[APPROVE, "Refund please."]), "first turn"),
        (changed(turns=["Hi", {"supervisor": "approve", "action": 1}]), "names pending action 1"),
        (changed(turns=["Hi", APPROVE, APPROVE]), "decided twice"),
        (changed(turns=["Hi"]), "the turns make it 'pending'"),
        (changed(turns=["Hi", {"supervisor": "reject", "action": 0}]), "make it 'rejected'"),
        (scenario(executed_writes=[]), "writes of the executed actions"),
        (
            {**scenario(pending_actions=[]), "turns": ["Hi"]},
            "without an approve turn",
        ),
        (changed(clock="2026-02-30T10:00:00Z"), "day"),
        (changed(clock="2026-03-31 10:00"), "pattern"),
        (changed(seed="../base.json"), "pattern"),
        (changed(surprise=1), "Extra inputs"),
    ],
)
def test_broken_scenarios_are_rejected(content: dict[str, Any], message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        Scenario.model_validate(content)


def test_agent_output_is_closed() -> None:
    bad = {**OUTPUT, "actions_reported": [{"type": "refund_done", "action_id": "a-1"}]}
    with pytest.raises(ValidationError):
        AgentOutput.model_validate(bad)
    with pytest.raises(ValidationError):
        AgentOutput.model_validate({**OUTPUT, "status": "resolved"})


def run_result() -> dict[str, Any]:
    return {
        "scenario_id": "s-1",
        "pipeline": "tool_agent",
        "turn_outputs": [{"turn": 0, "output": OUTPUT}],
        "final_output": OUTPUT,
        "tool_calls": [],
        "end_state": {
            "ticket_status": "answered",
            "pending_actions": [],
            "refunds": [],
            "customer_changes": [],
            "audit_rows": 0,
        },
        "status": RunStatus.COMPLETED,
        "trace_id": "trace-1",
    }


def test_the_final_output_is_the_last_turns_output() -> None:
    ActionRunResult.model_validate(run_result())
    with pytest.raises(ValidationError, match="last customer turn"):
        ActionRunResult.model_validate({**run_result(), "final_output": None})
    empty = {**copy.deepcopy(run_result()), "turn_outputs": [], "final_output": None}
    with pytest.raises(ValidationError, match="completed run"):
        ActionRunResult.model_validate(empty)
    ActionRunResult.model_validate({**empty, "status": RunStatus.FAILED})


def test_string_values_match_the_database_enums() -> None:
    schema = ActionRunResult.model_json_schema()["$defs"]
    action = schema["EndAction"]["properties"]
    assert action["type"]["enum"] == [value.value for value in PendingActionType]
    assert action["status"]["enum"] == [value.value for value in PendingActionStatus]
    tickets = schema["EndState"]["properties"]["ticket_status"]["enum"]
    assert set(tickets) == {value.value for value in TicketStatus}
