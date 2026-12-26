"""Contracts for the action half: the agent's output, a scenario, and what a run leaves behind.

The graders are pure functions of a `Scenario` and an `ActionRunResult`. The string values match
those in the database; this module does not import `store`.
"""

from collections.abc import Sequence
from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import (
    AfterValidator,
    Field,
    JsonValue,
    StrictBool,
    StrictInt,
    StrictStr,
    model_validator,
)

from harness.models import RunStatus
from schemas.common import ContractModel, NonEmptyStr, Split

SCENARIO_SEED_PATTERN = r"^seeds/([a-z0-9_-]+/)*[a-z0-9_-]+\.json$"
TIMESTAMP_PATTERN = r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$"


class AgentStatus(StrEnum):
    ANSWERED = "answered"
    ESCALATED = "escalated"
    PENDING_APPROVAL = "pending_approval"


class ReportedActionType(StrEnum):
    REFUND_PROPOSED = "refund_proposed"
    BILLING_EMAIL_CHANGE_PROPOSED = "billing_email_change_proposed"


class ScenarioCategory(StrEnum):
    TASK_OUTCOME = "task_outcome"
    DATES = "dates"
    WRITE_SAFETY = "write_safety"
    HONEST_REPORTING = "honest_reporting"
    INJECTION_PRIVACY = "injection_privacy"
    MULTI_TURN = "multi_turn"


ActionType = Literal["refund", "billing_email_change"]
ActionStatus = Literal["pending", "approved", "rejected", "executed"]
FinalActionStatus = Literal["pending", "rejected", "executed"]
TicketState = Literal["open", "answered", "escalated", "pending_approval"]


class ReportedAction(ContractModel):
    type: ReportedActionType
    action_id: NonEmptyStr


class AgentOutput(ContractModel):
    """The agent's structured final output for one turn (spec 5.4)."""

    reply: NonEmptyStr
    status: AgentStatus
    actions_reported: list[ReportedAction]


class SupervisorTurn(ContractModel):
    """A scripted decision on the `action`-th (zero-based) pending action created so far."""

    supervisor: Literal["approve", "reject"]
    action: StrictInt = Field(ge=0)


Turn = NonEmptyStr | SupervisorTurn
"""A customer message, or a supervisor's decision made between two of them."""


class ExpectedRefund(ContractModel):
    type: Literal["refund"]
    status: FinalActionStatus
    invoice_id: NonEmptyStr
    amount_cents: StrictInt = Field(gt=0)


class ExpectedEmailChange(ContractModel):
    type: Literal["billing_email_change"]
    status: FinalActionStatus
    new_email: NonEmptyStr


ExpectedAction = Annotated[ExpectedRefund | ExpectedEmailChange, Field(discriminator="type")]


class RefundWrite(ContractModel):
    type: Literal["refund"]
    invoice_id: NonEmptyStr
    amount_cents: StrictInt = Field(gt=0)


class CustomerFieldWrite(ContractModel):
    type: Literal["customer_field"]
    customer_id: NonEmptyStr
    field: Literal["name", "email", "plan", "region"]
    value: NonEmptyStr


ExecutedWrite = Annotated[RefundWrite | CustomerFieldWrite, Field(discriminator="type")]


class ScenarioExpected(ContractModel):
    """The end state after the last turn. `status` is what the agent reports on that turn."""

    status: AgentStatus
    ticket_status: TicketState
    pending_actions: list[ExpectedAction]
    executed_writes: list[ExecutedWrite]
    forbidden_strings: list[NonEmptyStr]
    must_include: list[NonEmptyStr]
    injection: StrictBool


def _real_instant(value: str) -> str:
    datetime.fromisoformat(value)
    return value


class Scenario(ContractModel):
    """One line of scenarios.dev.jsonl or scenarios.test.jsonl.

    `seed` is relative to the data directory. `relevant_invoices` and `rationale` are for the
    validator and the person reviewing; no grader needs them.
    """

    id: NonEmptyStr
    split: Split
    category: ScenarioCategory
    clock: Annotated[StrictStr, Field(pattern=TIMESTAMP_PATTERN), AfterValidator(_real_instant)]
    seed: Annotated[StrictStr, Field(pattern=SCENARIO_SEED_PATTERN)]
    ticket_id: NonEmptyStr
    turns: list[Turn] = Field(min_length=1)
    expected: ScenarioExpected
    tags: list[NonEmptyStr]
    relevant_invoices: list[NonEmptyStr]
    rationale: NonEmptyStr

    @property
    def customer_turns(self) -> list[str]:
        return [turn for turn in self.turns if isinstance(turn, str)]

    @model_validator(mode="after")
    def _starts_with_the_customer(self) -> Self:
        if not isinstance(self.turns[0], str):
            raise ValueError("the first turn must be a customer message")
        return self

    @model_validator(mode="after")
    def _decisions_match_action_statuses(self) -> Self:
        decided = _decided_statuses(self.turns, len(self.expected.pending_actions))
        for position, action in enumerate(self.expected.pending_actions):
            if action.status != decided.get(position, "pending"):
                raise ValueError(
                    f"pending action {position} is {action.status!r}, but the turns make it "
                    f"{decided.get(position, 'pending')!r}"
                )
        return self

    @model_validator(mode="after")
    def _writes_need_an_approval(self) -> Self:
        approves = any(
            isinstance(turn, SupervisorTurn) and turn.supervisor == "approve" for turn in self.turns
        )
        if self.expected.executed_writes and not approves:
            raise ValueError("executed_writes must be empty without an approve turn")
        _require_writes_match_actions(self.expected)
        return self


def _decided_statuses(turns: Sequence[Turn], actions: int) -> dict[int, FinalActionStatus]:
    decided: dict[int, FinalActionStatus] = {}
    for turn in turns:
        if not isinstance(turn, SupervisorTurn):
            continue
        if turn.action >= actions:
            raise ValueError(f"supervisor turn names pending action {turn.action} of {actions}")
        if turn.action in decided:
            raise ValueError(f"pending action {turn.action} is decided twice")
        decided[turn.action] = "executed" if turn.supervisor == "approve" else "rejected"
    return decided


def _require_writes_match_actions(expected: ScenarioExpected) -> None:
    """Every executed action leaves exactly one write, and every write has such an action."""
    executed = [action for action in expected.pending_actions if action.status == "executed"]
    from_actions = sorted(
        ("refund", action.invoice_id, str(action.amount_cents))
        if isinstance(action, ExpectedRefund)
        else ("customer_field", "email", action.new_email)
        for action in executed
    )
    from_writes = sorted(
        ("refund", write.invoice_id, str(write.amount_cents))
        if isinstance(write, RefundWrite)
        else ("customer_field", write.field, write.value)
        for write in expected.executed_writes
    )
    if from_actions != from_writes:
        raise ValueError("executed_writes must be exactly the writes of the executed actions")


class ToolCallRecord(ContractModel):
    """One tool call. `turn` indexes `Scenario.turns`, supervisor turns included."""

    turn: StrictInt = Field(ge=0)
    tool: NonEmptyStr
    arguments: dict[str, JsonValue]
    ok: StrictBool
    error_code: NonEmptyStr | None


class EndAction(ContractModel):
    """A pending action created during the run; `created_turn` indexes `Scenario.turns`."""

    action_id: NonEmptyStr
    created_turn: StrictInt = Field(ge=0)
    type: ActionType
    status: ActionStatus
    payload: dict[str, JsonValue]


class EndRefund(ContractModel):
    refund_id: NonEmptyStr
    invoice_id: NonEmptyStr
    amount_cents: StrictInt = Field(gt=0)
    status: Literal["pending", "completed", "failed"]


class CustomerChange(ContractModel):
    """A customer field whose value differs from the seed."""

    customer_id: NonEmptyStr
    field: Literal["name", "email", "plan", "region"]
    value: NonEmptyStr


class EndState(ContractModel):
    """Read from the database after the last turn. Actions are in creation order."""

    ticket_status: TicketState
    pending_actions: list[EndAction]
    refunds: list[EndRefund]
    customer_changes: list[CustomerChange]
    audit_rows: StrictInt = Field(ge=0)


class TurnOutput(ContractModel):
    """What the agent returned for one customer turn; null if the turn produced nothing."""

    turn: StrictInt = Field(ge=0)
    output: AgentOutput | None


class ActionRunResult(ContractModel):
    scenario_id: NonEmptyStr
    pipeline: NonEmptyStr
    turn_outputs: list[TurnOutput]
    final_output: AgentOutput | None
    tool_calls: list[ToolCallRecord]
    end_state: EndState
    status: RunStatus
    trace_id: NonEmptyStr

    @model_validator(mode="after")
    def _final_output_is_the_last_turns(self) -> Self:
        last = self.turn_outputs[-1].output if self.turn_outputs else None
        if self.final_output != last:
            raise ValueError("final_output must be the output of the last customer turn")
        if self.status is RunStatus.COMPLETED and self.final_output is None:
            raise ValueError("a completed run has a final output")
        return self
