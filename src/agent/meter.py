"""Counts the model calls that really reach the API. Cache hits never get here."""

import threading
from dataclasses import dataclass, replace

from pydantic import BaseModel, JsonValue

from agent.model import AgentModel, ModelReply, ModelRequest
from agent.runner import AgentBackends
from harness import Usage
from pipeline.models_adapter import ChatModel


@dataclass(frozen=True)
class Spend:
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0


class Meter:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._spend = Spend()

    @property
    def spend(self) -> Spend:
        with self._lock:
            return self._spend

    def add(self, usage: Usage) -> None:
        with self._lock:
            self._spend = Spend(
                self._spend.calls + 1,
                self._spend.input_tokens + usage.input_tokens,
                self._spend.output_tokens + usage.output_tokens,
                self._spend.cost_usd + usage.cost_usd,
            )

    def wrap(self, backends: AgentBackends) -> AgentBackends:
        return replace(
            backends,
            model=_MeteredModel(backends.model, self),
            check_chat=_MeteredChat(backends.check_chat, self),
        )


class _MeteredModel:
    def __init__(self, model: AgentModel, meter: Meter) -> None:
        self._model = model
        self._meter = meter

    def create(self, request: ModelRequest) -> tuple[ModelReply, Usage]:
        reply, usage = self._model.create(request)
        self._meter.add(usage)
        return reply, usage


class _MeteredChat:
    def __init__(self, chat: ChatModel, meter: Meter) -> None:
        self._chat = chat
        self._meter = meter

    def complete(
        self, system: str, user: str, schema: type[BaseModel] | None = None
    ) -> tuple[JsonValue, Usage]:
        reply, usage = self._chat.complete(system, user, schema)
        self._meter.add(usage)
        return reply, usage
