"""What changes the live database: a customer message with its agent turn, and decisions."""

import sqlite3
import uuid
from collections.abc import Callable, Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from threading import Lock

from agent.model import AgentModel, AnthropicAgentModel
from agent.turn import AgentSettings, SupportAgent, TurnRequest
from api import reads
from api.errors import ApiFailure
from api.limits import TurnLimits
from api.models import DecisionResponse, MessageResponse, ToolCallView
from mcp_server.approvals import approve_action, reject_action
from mcp_server.clock import SystemClock
from mcp_server.errors import ErrorCode
from mcp_server.wiring import Backends, build_help_desk, default_backends
from pipeline.config import Config
from store import repo
from store.clock import Clock
from store.db import connect, transaction
from store.models import MessageAuthor, Role, TicketMessage

SUPERVISOR_ROLE = "supervisor"
UNTRUSTED_CALLER = "api-caller"

_DECISION_STATUS = {
    ErrorCode.FORBIDDEN: 403,
    ErrorCode.NOT_FOUND: 404,
    ErrorCode.INTERNAL_ERROR: 500,
}


@dataclass(frozen=True)
class LiveBackends:
    """The model-backed parts: the agent's model, and what `check_policy` runs on."""

    model: AgentModel
    desk: Backends


BackendFactory = Callable[[Config], LiveBackends]


def default_live_backends(config: Config) -> LiveBackends:
    """The Anthropic API. No key is read and nothing is loaded until the first turn."""
    model = AnthropicAgentModel(config.models.price_of(config.models.chat))
    return LiveBackends(model, default_backends(config))


class WallClock(Clock):
    """The real time, in the clock type the agent takes."""

    def __init__(self) -> None:
        super().__init__(SystemClock().now())

    def now(self) -> datetime:
        return SystemClock().now()


class LiveDesk:
    """One agent turn runs at a time, so two messages cannot interleave in a conversation."""

    def __init__(
        self,
        config: Config,
        database: Path,
        clock: Clock,
        backends: LiveBackends,
        limits: TurnLimits,
    ) -> None:
        self.database = database
        self.limits = limits
        self._clock = clock
        self._turn_lock = Lock()
        desk = build_help_desk(config, database, clock, backends.desk)
        settings = AgentSettings(
            model_id=config.models.chat,
            repeat=1,
            traces_dir=database.parent / "live-traces",
            cache=backends.desk.settings.cache,
        )
        self._agent = SupportAgent(desk, database, clock, backends.model, settings)

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        with closing(connect(self.database)) as open_connection:
            yield open_connection

    def post_message(self, ticket_id: str, text: str) -> MessageResponse:
        with self.connection() as connection:
            reads.require_ticket(connection, ticket_id)
        if not self._turn_lock.acquire(blocking=False):
            raise ApiFailure(409, "turn_in_progress", "The agent is still working. Wait for it.")
        try:
            self.limits.take()
            return self._run_turn(ticket_id, text)
        finally:
            self._turn_lock.release()

    def _run_turn(self, ticket_id: str, text: str) -> MessageResponse:
        self._store_customer_message(ticket_id, text)
        trace_id = f"live-{ticket_id}-{uuid.uuid4().hex[:8]}"
        request = TurnRequest(ticket_id=ticket_id, message=text)
        result, _ = self._agent.run(request, trace_id=trace_id)
        if result.output is None:
            raise ApiFailure(502, "turn_failed", "The agent run failed. See the server log.")
        with self.connection() as connection:
            detail = reads.ticket_detail(connection, ticket_id)
        calls = [ToolCallView(**call.model_dump(exclude={"result"})) for call in result.tool_calls]
        return MessageResponse(
            output=result.output, tool_calls=calls, run_status=result.status, ticket=detail
        )

    def _store_customer_message(self, ticket_id: str, text: str) -> None:
        with self.connection() as connection, transaction(connection):
            message = TicketMessage(
                id=repo.next_id(connection, repo.IdKind.TICKET_MESSAGE),
                ticket_id=ticket_id,
                author=MessageAuthor.CUSTOMER,
                body=text,
                created_at=self._clock.now(),
            )
            repo.insert_message(connection, message)

    def decide(self, action_id: str, caller_role: str | None, *, approve: bool) -> DecisionResponse:
        """A caller who is not the supervisor is refused by the server rule, which audits it."""
        trusted = caller_role == SUPERVISOR_ROLE
        role = Role.SUPERVISOR if trusted else Role.AGENT
        name = SUPERVISOR_ROLE if trusted else UNTRUSTED_CALLER
        decide = approve_action if approve else reject_action
        with self.connection() as connection:
            result = decide(connection, action_id, name, role, self._clock)
        if result.error is not None:
            status = _DECISION_STATUS.get(result.error.code, 409)
            raise ApiFailure(status, result.error.code.value, result.error.message)
        data = result.unwrap()
        return DecisionResponse(
            action_id=data.action_id, status=data.status, refund_id=data.refund_id
        )
