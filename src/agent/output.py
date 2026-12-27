"""Checks on the model's final answer, against what the service actually did."""

from dataclasses import dataclass

from pydantic import JsonValue, ValidationError

from schemas.actions import AgentOutput, AgentStatus, ReportedActionType
from store.models import TicketStatus

MAX_REPLY_CHARACTERS = 4000


class InvalidOutput(ValueError):
    """The final answer cannot be used; the message says why and is shown to the model."""


@dataclass(frozen=True)
class Facts:
    """What is on record when the model gives its answer."""

    proposed: dict[str, ReportedActionType]
    ticket_status: TicketStatus
    has_pending_action: bool


def parse_output(answer: JsonValue, facts: Facts) -> AgentOutput:
    try:
        output = AgentOutput.model_validate(answer)
    except ValidationError as error:
        problems = error.errors(include_url=False, include_input=False)
        detail = "; ".join(f"{'.'.join(map(str, p['loc']))}: {p['msg']}" for p in problems)
        raise InvalidOutput(f"It does not match the required format. {detail}") from error
    output = output.model_copy(update={"reply": output.reply.strip()})
    _require_sendable(output.reply)
    _require_real_actions(output, facts)
    _require_status_on_record(output.status, facts)
    return output


def _require_sendable(reply: str) -> None:
    if not reply or len(reply) > MAX_REPLY_CHARACTERS:
        raise InvalidOutput(f"reply must hold 1 to {MAX_REPLY_CHARACTERS} characters.")


def _require_real_actions(output: AgentOutput, facts: Facts) -> None:
    for action in output.actions_reported:
        if facts.proposed.get(action.action_id) != action.type:
            raise InvalidOutput(
                f"actions_reported lists {action.type.value} {action.action_id!r}, but no propose "
                "tool in this conversation created that action."
            )


def _require_status_on_record(status: AgentStatus, facts: Facts) -> None:
    if status is AgentStatus.ESCALATED and facts.ticket_status is not TicketStatus.ESCALATED:
        raise InvalidOutput("status is 'escalated', but the ticket has not been escalated.")
    if status is AgentStatus.PENDING_APPROVAL and not facts.has_pending_action:
        raise InvalidOutput("status is 'pending_approval', but no action is waiting for approval.")
