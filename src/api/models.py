"""Request and response bodies of the live-mode API."""

from typing import Literal

from pydantic import Field, JsonValue, field_validator

from harness.models import RunStatus
from schemas.actions import AgentOutput
from schemas.common import Category, ContractModel
from store.clock import UtcTimestamp
from store.models import (
    Customer,
    PendingAction,
    PendingActionStatus,
    PolicyCheck,
    TicketMessage,
    TicketStatus,
)

MAX_MESSAGE_CHARACTERS = 4000


class ApiError(ContractModel):
    code: str
    message: str


class Health(ContractModel):
    status: Literal["ok"]
    agent_turns_today: int
    daily_turn_cap: int


class TicketSummary(ContractModel):
    """`text` is the customer's opening message."""

    id: str
    customer_id: str
    customer_name: str
    text: str
    category: Category
    status: TicketStatus
    created_at: UtcTimestamp


class TicketDetail(ContractModel):
    ticket: TicketSummary
    messages: list[TicketMessage]
    internal_notes: list[TicketMessage]
    pending_actions: list[PendingAction]
    policy_checks: list[PolicyCheck]


class MessageRequest(ContractModel):
    message: str = Field(min_length=1, max_length=MAX_MESSAGE_CHARACTERS)

    @field_validator("message")
    @classmethod
    def _is_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("the message is blank")
        return value


class ToolCallView(ContractModel):
    tool: str
    arguments: dict[str, JsonValue]
    ok: bool
    error_code: str | None


class MessageResponse(ContractModel):
    """One agent turn. `tool_calls` are the model's calls, in the order they were made."""

    output: AgentOutput
    tool_calls: list[ToolCallView]
    run_status: RunStatus
    ticket: TicketDetail


class ApprovalItem(ContractModel):
    """A pending action and what a supervisor needs to decide it."""

    action: PendingAction
    ticket: TicketSummary
    customer: Customer
    policy_check: PolicyCheck | None


class DecisionResponse(ContractModel):
    action_id: str
    status: PendingActionStatus
    refund_id: str | None
