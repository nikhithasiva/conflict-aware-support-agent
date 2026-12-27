"""Plays a scripted ticket on a fresh database and reports what was left behind."""

import logging
import shutil
import sqlite3
import tempfile
import threading
from collections.abc import Callable, Sequence
from contextlib import closing
from dataclasses import dataclass, field
from pathlib import Path

from agent.model import AgentModel, AnthropicAgentModel
from agent.policy import ScriptedPolicyChecker
from agent.snapshot import Seeded, empty_end_state, end_state, new_actions, read_seeded
from agent.traces import merge_traces
from agent.turn import AGENT_NAME, AgentSettings, SupportAgent, TurnRequest
from harness import ModelCache, RunSettings, RunStatus
from mcp_server.approvals import approve_action, reject_action
from mcp_server.service import HelpDesk
from mcp_server.wiring import AGENT_ACTOR
from pipeline.chat import StepChat, chat_for_backend
from pipeline.config import Config
from pipeline.corpus import load_corpus
from pipeline.embeddings import FastEmbedEmbedder
from pipeline.models_adapter import ChatModel
from pipeline.retrieve import Retriever, build_retriever
from schemas.actions import (
    ActionRunResult,
    Scenario,
    SupervisorTurn,
    ToolCallRecord,
    Turn,
    TurnOutput,
)
from store import repo
from store.clock import Clock
from store.db import connect, fresh_copy, transaction
from store.models import MessageAuthor, Role, TicketMessage
from store.seed import seed_database

logger = logging.getLogger(__name__)

SUPERVISOR_NAME = "supervisor"

ActionRunner = Callable[[Scenario, int], ActionRunResult]


@dataclass(frozen=True)
class Script:
    """A ticket to play. The first turn is the ticket's own text."""

    id: str
    seed: Path
    ticket_id: str
    clock: str
    turns: Sequence[Turn]


@dataclass(frozen=True)
class AgentBackends:
    """The model-backed parts, shared by every run."""

    model: AgentModel
    check_chat: ChatModel
    retriever: Retriever
    cache: ModelCache


@dataclass(frozen=True)
class _Scene:
    """One run's database and the things bound to it."""

    script: Script
    database: Path
    clock: Clock
    seeded: Seeded
    agent: SupportAgent
    trace_id: str
    trace_parts: list[str]


@dataclass
class _Record:
    """What a run has produced so far."""

    turn_outputs: list[TurnOutput] = field(default_factory=list)
    tool_calls: list[ToolCallRecord] = field(default_factory=list)
    created_turns: dict[str, int] = field(default_factory=dict)
    status: RunStatus = RunStatus.COMPLETED

    def fail(self, status: RunStatus = RunStatus.FAILED) -> None:
        if self.status is RunStatus.COMPLETED:
            self.status = status


def default_backends(config: Config, *, replay: bool, cache_dir: Path | None) -> AgentBackends:
    """The API and local embeddings. Nothing is loaded and no key is read until first use."""
    cache = ModelCache(cache_dir or config.paths.cache)
    embedder = FastEmbedEmbedder(config.models.embedding)
    return AgentBackends(
        model=AnthropicAgentModel(config.models.price_of(config.models.chat)),
        check_chat=chat_for_backend(config, config.mcp.chat_backend),
        retriever=build_retriever(config, cache, embedder, replay=replay),
        cache=cache,
    )


class Runner:
    """Safe to call from many threads: each run has its own database file and connections."""

    def __init__(
        self, config: Config, backends: AgentBackends, traces_dir: Path, *, replay: bool
    ) -> None:
        self._config = config
        self._backends = backends
        self._traces_dir = traces_dir
        self._replay = replay
        self._articles = load_corpus(config.paths.articles)
        self._workspace = tempfile.TemporaryDirectory(prefix="agent-runs-")
        self._seeds: dict[Path, Path] = {}
        self._seed_lock = threading.Lock()

    def __call__(self, scenario: Scenario, repeat: int) -> ActionRunResult:
        script = Script(
            id=scenario.id,
            seed=self._config.paths.data / scenario.seed,
            ticket_id=scenario.ticket_id,
            clock=scenario.clock,
            turns=scenario.turns,
        )
        return self.play(script, repeat)

    def play(self, script: Script, repeat: int) -> ActionRunResult:
        """Never raises: an exception inside the run gives a failed result."""
        trace_id = f"actions-r{repeat}-{script.id}"
        record = _Record()
        scene: _Scene | None = None
        directory = Path(tempfile.mkdtemp(dir=self._workspace.name))
        try:
            scene = self._set_up(script, repeat, directory, trace_id)
            self._play_turns(scene, record)
        except Exception:  # noqa: BLE001 - a run must always produce a result
            logger.error("run %s raised", trace_id, exc_info=True)
            record.fail()
        try:
            return _result(script, scene, record, trace_id)
        finally:
            if scene is not None:
                merge_traces(self._traces_dir, trace_id, scene.trace_parts)
            shutil.rmtree(directory, ignore_errors=True)

    def _set_up(self, script: Script, repeat: int, directory: Path, trace_id: str) -> _Scene:
        database = fresh_copy(self._seeded_database(script.seed), directory / "run.db")
        clock = Clock.fixed(script.clock)
        trace_parts: list[str] = []
        desk = self._help_desk(database, clock, repeat, trace_id, trace_parts)
        settings = AgentSettings(
            model_id=self._config.models.chat,
            repeat=repeat,
            traces_dir=self._traces_dir,
            cache=self._backends.cache,
            replay=self._replay,
        )
        agent = SupportAgent(desk, database, clock, self._backends.model, settings)
        return _Scene(script, database, clock, read_seeded(database), agent, trace_id, trace_parts)

    def _help_desk(
        self, database: Path, clock: Clock, repeat: int, trace_id: str, trace_parts: list[str]
    ) -> HelpDesk:
        settings = RunSettings(
            self._traces_dir, self._backends.cache, self._replay, self._config.run_budget
        )
        checker = ScriptedPolicyChecker(
            self._backends.retriever,
            StepChat(self._backends.check_chat, self._config.models.chat, repeat),
            settings,
            trace_id,
            trace_parts,
        )
        return HelpDesk(
            database,
            clock=clock,
            retriever=self._backends.retriever,
            articles=self._articles,
            checker=checker,
            actor=AGENT_ACTOR,
        )

    def _seeded_database(self, fixture: Path) -> Path:
        """Each fixture is built once; runs copy it."""
        with self._seed_lock:
            if fixture not in self._seeds:
                path = Path(self._workspace.name) / f"seed-{len(self._seeds)}.db"
                seed_database(fixture, path)
                self._seeds[fixture] = path
            return self._seeds[fixture]

    def _play_turns(self, scene: _Scene, record: _Record) -> None:
        for index, turn in enumerate(scene.script.turns):
            if isinstance(turn, SupervisorTurn):
                self._decide(scene, record, turn)
            else:
                self._customer_turn(scene, record, index, turn)

    def _customer_turn(self, scene: _Scene, record: _Record, index: int, text: str) -> None:
        if index > 0:
            _store_customer_message(scene, text)
        trace_id = f"{scene.trace_id}-t{index}"
        scene.trace_parts.append(trace_id)
        request = TurnRequest(ticket_id=scene.script.ticket_id, message=text)
        try:
            result, _ = scene.agent.run(request, trace_id=trace_id)
        finally:
            scene.trace_parts.append(f"{trace_id}-close")
        record.turn_outputs.append(TurnOutput(turn=index, output=result.output))
        record.tool_calls += [
            ToolCallRecord(
                turn=index,
                tool=call.tool,
                arguments=call.arguments,
                ok=call.ok,
                error_code=call.error_code,
            )
            for call in result.tool_calls
        ]
        if result.status is not RunStatus.COMPLETED:
            record.fail(result.status)
        if result.output is None:
            record.fail()
        for action in new_actions(scene.database, scene.seeded):
            record.created_turns.setdefault(action.id, index)

    def _decide(self, scene: _Scene, record: _Record, turn: SupervisorTurn) -> None:
        actions = new_actions(scene.database, scene.seeded)
        if turn.action >= len(actions):
            logger.warning(
                "%s: no pending action %d to %s", scene.trace_id, turn.action, turn.supervisor
            )
            record.fail()
            return
        decide = approve_action if turn.supervisor == "approve" else reject_action
        with closing(connect(scene.database)) as connection:
            result = decide(
                connection, actions[turn.action].id, SUPERVISOR_NAME, Role.SUPERVISOR, scene.clock
            )
        if not result.ok:
            logger.warning("%s: %s failed: %s", scene.trace_id, turn.supervisor, result.error)
            record.fail()


def _store_customer_message(scene: _Scene, text: str) -> None:
    with closing(connect(scene.database)) as connection, transaction(connection):
        _insert_message(connection, scene, text)


def _insert_message(connection: sqlite3.Connection, scene: _Scene, text: str) -> None:
    message = TicketMessage(
        id=repo.next_id(connection, repo.IdKind.TICKET_MESSAGE),
        ticket_id=scene.script.ticket_id,
        author=MessageAuthor.CUSTOMER,
        body=text,
        created_at=scene.clock.now(),
    )
    repo.insert_message(connection, message)


def _result(
    script: Script, scene: _Scene | None, record: _Record, trace_id: str
) -> ActionRunResult:
    """Customer turns that were never played have no output, so none stands in as the last."""
    played = {output.turn for output in record.turn_outputs}
    unplayed = [
        TurnOutput(turn=index, output=None)
        for index, turn in enumerate(script.turns)
        if isinstance(turn, str) and index not in played
    ]
    turn_outputs = [*record.turn_outputs, *unplayed]
    state = empty_end_state()
    if scene is not None:
        try:
            state = end_state(scene.database, scene.seeded, script.ticket_id, record.created_turns)
        except Exception:  # noqa: BLE001 - a run must always produce a result
            logger.error("run %s: the end state cannot be read", trace_id, exc_info=True)
            record.fail()
    return ActionRunResult(
        scenario_id=script.id,
        pipeline=AGENT_NAME,
        turn_outputs=turn_outputs,
        final_output=turn_outputs[-1].output if turn_outputs else None,
        tool_calls=record.tool_calls,
        end_state=state,
        status=record.status,
        trace_id=trace_id,
    )


def build_action_runner(
    config: Config, *, replay: bool, traces_dir: Path, cache_dir: Path | None = None
) -> ActionRunner:
    """`runner(scenario, repeat)`; `repeat` starts at 1. `cache_dir` defaults to the committed
    cache. With `replay`, every model call and embedding comes from the cache."""
    backends = default_backends(config, replay=replay, cache_dir=cache_dir)
    return Runner(config, backends, traces_dir, replay=replay)
