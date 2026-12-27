"""One customer turn: model rounds and tool calls, then the reply or an escalation.

Each round is a harness step holding one model call and the tool calls it asked for, so the trace
shows both. A second small pipeline closes the turn, and runs whatever happened in the first.
"""

import json
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

from pydantic import BaseModel, JsonValue

from agent.conversation import Conversation, customer_message
from agent.model import (
    ANSWER_TOOL,
    SENT_BY_CODE,
    AgentModel,
    JsonObject,
    ModelReply,
    ModelRequest,
    tool_definitions,
)
from agent.output import Facts, InvalidOutput, parse_output
from harness import (
    Budget,
    ModelCache,
    Pipeline,
    RunOutcome,
    RunSettings,
    RunStatus,
    Step,
    StepContext,
    Usage,
)
from mcp_server.catalog import ToolName
from mcp_server.errors import ErrorCode
from mcp_server.service import HelpDesk
from pipeline.act import HOLDING_REPLY
from schemas.actions import AgentOutput, AgentStatus
from store import repo
from store.clock import Clock
from store.db import connect
from store.models import ConversationRole, PendingActionStatus

AGENT_NAME = "tool_agent"
MAX_TOOL_CALLS = 8
MAX_OUTPUT_ATTEMPTS = 2
MAX_ROUNDS = MAX_TOOL_CALLS + MAX_OUTPUT_ATTEMPTS + 1
MAX_COST_USD_PER_TURN = 0.50
SYSTEM_PROMPT_PATH = Path(__file__).parent / "prompts" / "system.txt"


@cache
def system_prompt() -> str:
    return SYSTEM_PROMPT_PATH.read_text(encoding="utf-8").strip()


class ToolCall(BaseModel):
    """One call the model asked for, with the arguments the service was given."""

    tool: str
    arguments: JsonObject
    ok: bool
    error_code: str | None
    result: JsonObject


class TurnRequest(BaseModel):
    ticket_id: str
    message: str


@dataclass(frozen=True)
class TurnResult:
    output: AgentOutput | None
    tool_calls: list[ToolCall]
    status: RunStatus


class RoundRecord(BaseModel):
    """A round as the trace shows it."""

    stop_reason: str
    content: list[JsonObject]
    tool_calls: list[ToolCall]
    rejected: str | None = None


class CloseRecord(BaseModel):
    output: AgentOutput
    tool_calls: list[ToolCall]


@dataclass
class _Turn:
    """What one turn has done so far."""

    ticket_id: str
    key: str
    conversation: Conversation
    calls: list[ToolCall] = field(default_factory=list)
    rejections: int = 0
    capped: bool = False
    output: AgentOutput | None = None
    failure: str | None = None

    @property
    def done(self) -> bool:
        return self.capped or self.output is not None or self.rejections >= MAX_OUTPUT_ATTEMPTS


@dataclass(frozen=True)
class AgentSettings:
    model_id: str
    repeat: int
    traces_dir: Path
    cache: ModelCache
    replay: bool = False


class SupportAgent:
    """The agent behind the pipelines' `run(input) -> (result, trace_id)` interface.

    It holds no conversation state: history is read from the database at every round.
    """

    def __init__(
        self,
        desk: HelpDesk,
        database: Path,
        clock: Clock,
        model: AgentModel,
        settings: AgentSettings,
    ) -> None:
        self._desk = desk
        self._database = database
        self._clock = clock
        self._model = model
        self._settings = settings

    def run(self, input: TurnRequest, *, trace_id: str | None = None) -> tuple[TurnResult, str]:  # noqa: A002
        conversation = Conversation(self._database, input.ticket_id, self._clock)
        position = len(conversation.history()) + 1
        turn = _Turn(input.ticket_id, f"{input.ticket_id}:{position}", conversation)
        resolved = trace_id or f"{AGENT_NAME}-r{self._settings.repeat}-{turn.key}".replace(
            ":", "-m"
        )
        conversation.append((ConversationRole.USER, customer_message(input.message)))
        status = self._converse(turn, resolved)
        output = self._close(turn, f"{resolved}-close")
        return TurnResult(output, turn.calls, status), resolved

    def _settings_for(self, budget: Budget) -> RunSettings:
        return RunSettings(
            self._settings.traces_dir, self._settings.cache, self._settings.replay, budget
        )

    def _converse(self, turn: _Turn, trace_id: str) -> RunStatus:
        steps = [self._round_step(turn, number) for number in range(1, MAX_ROUNDS + 1)]
        budget = Budget(MAX_ROUNDS, MAX_COST_USD_PER_TURN)
        pipeline: Pipeline[_Turn, RunOutcome[_Turn]] = Pipeline(
            AGENT_NAME, steps, lambda outcome: outcome, self._settings_for(budget)
        )
        run = pipeline.run(turn, trace_id=trace_id)
        if run.result.failure is not None:
            turn.failure = f"The agent run stopped: {run.result.failure.reason}"
            return run.status
        if turn.output is None and not turn.capped:
            turn.failure = "The agent gave no valid final answer."
            return RunStatus.FAILED
        return RunStatus.COMPLETED

    def _round_step(self, turn: _Turn, number: int) -> Step[_Turn, RoundRecord]:
        def run(context: StepContext[_Turn]) -> RoundRecord:
            reply = self._ask(context, turn)
            if reply.stop_reason == "tool_use":
                return self._use_tools(turn, reply)
            return self._without_answer(turn, reply)

        def describe_input(context: StepContext[_Turn]) -> object:
            return {"ticket_id": turn.ticket_id, "latest": turn.conversation.api_messages()[-1]}

        return Step(
            f"round-{number}", run, when=lambda _: not turn.done, describe_input=describe_input
        )

    def _ask(self, context: StepContext[_Turn], turn: _Turn) -> ModelReply:
        request = ModelRequest(
            model=self._settings.model_id,
            system=system_prompt(),
            tools=tool_definitions(),
            messages=turn.conversation.api_messages(),
        )

        def perform() -> tuple[JsonValue, Usage]:
            reply, usage = self._model.create(request)
            return reply.model_dump(mode="json"), usage

        response = context.model.call(
            model=request.model,
            prompt=request.cache_prompt(),
            params=request.cache_params(self._settings.repeat),
            perform=perform,
        )
        return ModelReply.model_validate(response)

    def _use_tools(self, turn: _Turn, reply: ModelReply) -> RoundRecord:
        """Run the desk calls first, so an answer given beside them is checked against them."""
        first_new = len(turn.calls)
        requests = reply.blocks("tool_use")
        results = [self._result_block(turn, b) for b in requests if b["name"] != ANSWER_TOOL]
        rejected = None
        for block in (b for b in requests if b["name"] == ANSWER_TOOL):
            result, rejected = self._take_answer(turn, block)
            results.append(result)
        turn.conversation.append(
            (ConversationRole.ASSISTANT, [*reply.content]), (ConversationRole.TOOL, [*results])
        )
        return RoundRecord(
            stop_reason=reply.stop_reason,
            content=reply.content,
            tool_calls=turn.calls[first_new:],
            rejected=rejected,
        )

    def _take_answer(self, turn: _Turn, block: JsonObject) -> tuple[JsonObject, str | None]:
        """The result block for a `submit_answer` request, and why it was rejected if it was."""
        if turn.done:
            return _tool_result(block, "Not used: the turn has ended.", True), None
        try:
            turn.output = parse_output(block.get("input"), self._facts(turn))
        except InvalidOutput as error:
            turn.rejections += 1
            message = f"Your final answer was rejected: {error} Answer again."
            return _tool_result(block, message, True), str(error)
        return _tool_result(block, "Accepted.", False), None

    def _result_block(self, turn: _Turn, block: JsonObject) -> JsonObject:
        """Every tool request gets a result, also the ones over the cap, which are not run."""
        if len(turn.calls) >= MAX_TOOL_CALLS:
            turn.capped = True
            return _tool_result(block, f"Not run: the limit of {MAX_TOOL_CALLS} calls.", True)
        call = self._call(turn, str(block["name"]), block.get("input"))
        turn.calls.append(call)
        content = json.dumps(call.result, ensure_ascii=False, sort_keys=True)
        return _tool_result(block, content, not call.ok)

    def _call(self, turn: _Turn, name: str, sent: JsonValue) -> ToolCall:
        """Through the service, on this run's ticket whatever the model sent."""
        given = sent if isinstance(sent, dict) else {}
        # sorted, so a live reply and its cached copy give the same record
        arguments: JsonObject = dict(sorted({**given, "ticket_id": turn.ticket_id}.items()))
        if name in SENT_BY_CODE:
            error: JsonObject = {
                "code": ErrorCode.FORBIDDEN.value,
                "message": "Give your reply as the final answer instead.",
            }
            return _record(name, arguments, {"ok": False, "error": error})
        return _record(name, arguments, self._desk.call(name, arguments).payload())

    def _without_answer(self, turn: _Turn, reply: ModelReply) -> RoundRecord:
        """The model stopped, or was cut off, without calling `submit_answer`."""
        rejected = f"The turn ended without {ANSWER_TOOL} ({reply.stop_reason})."
        turn.rejections += 1
        entries: list[tuple[ConversationRole, JsonValue]] = []
        if reply.content:
            entries.append((ConversationRole.ASSISTANT, [*reply.content]))
            entries += _unrun_results(reply)
        if not turn.done:
            feedback = (
                f"Your answer was rejected. {rejected} Give your final answer by calling "
                f"{ANSWER_TOOL}."
            )
            entries.append((ConversationRole.USER, feedback))
        turn.conversation.append(*entries)
        return RoundRecord(
            stop_reason=reply.stop_reason,
            content=reply.content,
            tool_calls=[],
            rejected=rejected,
        )

    def _facts(self, turn: _Turn) -> Facts:
        with self._connection() as connection:
            pending = repo.list_pending_actions(
                connection, turn.ticket_id, PendingActionStatus.PENDING
            )
            status = repo.get_ticket(connection, turn.ticket_id).status
        return Facts(turn.conversation.proposed_actions(), status, bool(pending))

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        with closing(connect(self._database)) as connection:
            yield connection

    def _close(self, turn: _Turn, trace_id: str) -> AgentOutput | None:
        """Send the reply; without a usable answer, escalate and send the holding reply."""

        def run(context: StepContext[_Turn]) -> CloseRecord:
            calls: list[ToolCall] = []
            output = turn.output
            if output is None or turn.failure is not None or turn.capped:
                calls.append(self._escalate(turn))
                output = AgentOutput(
                    reply=HOLDING_REPLY, status=AgentStatus.ESCALATED, actions_reported=[]
                )
                self._note_holding_reply(turn, output)
            calls.append(self._send(turn, output.reply))
            return CloseRecord(output=output, tool_calls=calls)

        pipeline: Pipeline[_Turn, AgentOutput | None] = Pipeline(
            AGENT_NAME,
            [Step("close", run, describe_input=_describe_close(turn))],
            _closed_output,
            self._settings_for(Budget()),
        )
        return pipeline.run(turn, trace_id=trace_id).result

    def _send(self, turn: _Turn, body: str) -> ToolCall:
        key = f"agent-runtime:reply:{turn.key}"
        arguments: JsonObject = {
            "ticket_id": turn.ticket_id,
            "idempotency_key": key,
            "body": body,
        }
        return self._required(ToolName.REPLY_TO_TICKET, arguments)

    def _escalate(self, turn: _Turn) -> ToolCall:
        reason = (
            f"The agent reached its limit of {MAX_TOOL_CALLS} tool calls."
            if turn.capped
            else "The agent could not finish this turn."
        )
        arguments: JsonObject = {
            "ticket_id": turn.ticket_id,
            "idempotency_key": f"agent-runtime:escalate:{turn.key}",
            "reason": reason,
            "note": (turn.failure or reason)[:4000],
        }
        return self._required(ToolName.ESCALATE_TICKET, arguments)

    def _required(self, tool: ToolName, arguments: JsonObject) -> ToolCall:
        call = _record(tool.value, arguments, self._desk.call(tool.value, arguments).payload())
        if not call.ok:
            raise RuntimeError(f"{tool.value} failed: {call.error_code}")
        return call

    def _note_holding_reply(self, turn: _Turn, output: AgentOutput) -> None:
        """So that the next turn knows what the customer was told."""
        history = turn.conversation.history()
        if history[-1].role is not ConversationRole.ASSISTANT:
            content: JsonValue = [{"type": "text", "text": output.model_dump_json()}]
            turn.conversation.append((ConversationRole.ASSISTANT, content))


def _record(tool: str, arguments: JsonObject, result: JsonObject) -> ToolCall:
    error = result.get("error")
    code = str(error["code"]) if isinstance(error, dict) else None
    return ToolCall(tool=tool, arguments=arguments, ok=code is None, error_code=code, result=result)


def _tool_result(block: JsonObject, content: str, is_error: bool) -> JsonObject:
    return {
        "type": "tool_result",
        "tool_use_id": block["id"],
        "content": content,
        "is_error": is_error,
    }


def _unrun_results(reply: ModelReply) -> list[tuple[ConversationRole, JsonValue]]:
    """A truncated response may hold tool requests; the API needs a result for each."""
    results = [
        _tool_result(block, "Not run: the response was cut off.", True)
        for block in reply.blocks("tool_use")
    ]
    return [(ConversationRole.TOOL, [*results])] if results else []


def _describe_close(turn: _Turn) -> Callable[[StepContext[_Turn]], object]:
    def describe(context: StepContext[_Turn]) -> object:
        return {"ticket_id": turn.ticket_id, "capped": turn.capped, "failure": turn.failure}

    return describe


def _closed_output(outcome: RunOutcome[_Turn]) -> AgentOutput | None:
    if outcome.failure is not None:
        return None
    return outcome.output("close", CloseRecord).output
