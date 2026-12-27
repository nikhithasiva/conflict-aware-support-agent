"""The model boundary for the tool loop: one request, one reply, and the tool definitions."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol, cast

import anthropic
from anthropic.types import Message, MessageParam, ToolParam
from pydantic import BaseModel, JsonValue

from harness import Usage
from mcp_server.catalog import TOOL_SPECS, ToolName
from pipeline.models_adapter import TOKENS_PER_PRICE_UNIT, TokenPrice, load_api_key
from schemas.actions import AgentOutput

TIMEOUT_SECONDS = 180.0
MAX_TOKENS = 8000

SENT_BY_CODE = frozenset({ToolName.REPLY_TO_TICKET})
"""The final reply is sent by the runtime, so the model is not offered the tool."""

ANSWER_TOOL = "submit_answer"
"""How the model gives its final answer. It is not a help-desk tool: it is never run through the
service and does not count against the tool-call cap."""

JsonObject = dict[str, JsonValue]


@dataclass(frozen=True)
class ModelRequest:
    """Everything that determines a response."""

    model: str
    system: str
    tools: list[JsonObject]
    messages: list[JsonObject]
    max_tokens: int = MAX_TOKENS

    def cache_prompt(self) -> JsonObject:
        return {"system": self.system, "tools": [*self.tools], "messages": [*self.messages]}

    def cache_params(self, repeat: int) -> Mapping[str, JsonValue]:
        return {"repeat": repeat, "max_tokens": self.max_tokens}


class ModelReply(BaseModel):
    """The parts of a response the loop reads; `content` blocks are kept as the API sent them."""

    stop_reason: str
    content: list[JsonObject]

    def blocks(self, kind: str) -> list[JsonObject]:
        return [block for block in self.content if block.get("type") == kind]


class AgentModel(Protocol):
    def create(self, request: ModelRequest) -> tuple[ModelReply, Usage]: ...


def tool_definitions() -> list[JsonObject]:
    """The tools the model sees. `ticket_id` is hidden: the runtime supplies it."""
    desk_tools: list[JsonObject] = [
        {
            "name": spec.name.value,
            "description": spec.description,
            "input_schema": _without_ticket_id(spec.request_type.model_json_schema()),
        }
        for spec in TOOL_SPECS.values()
        if spec.name not in SENT_BY_CODE
    ]
    return [*desk_tools, _answer_tool()]


def _answer_tool() -> JsonObject:
    return {
        "name": ANSWER_TOOL,
        "description": "Give your final answer for this turn, once, when you have finished. The "
        "reply is sent to the customer exactly as written.",
        "input_schema": anthropic.transform_schema(AgentOutput.model_json_schema()),
    }


def _without_ticket_id(schema: JsonObject) -> JsonObject:
    properties = cast(JsonObject, schema.get("properties", {}))
    required = cast(list[JsonValue], schema.get("required", []))
    return {
        **schema,
        "properties": {name: value for name, value in properties.items() if name != "ticket_id"},
        "required": [name for name in required if name != "ticket_id"],
    }


class AnthropicAgentModel:
    """The Messages API. The client and the key are only loaded on the first call."""

    def __init__(self, price: TokenPrice) -> None:
        self._price = price
        self._client: anthropic.Anthropic | None = None

    def create(self, request: ModelRequest) -> tuple[ModelReply, Usage]:
        if self._client is None:
            self._client = anthropic.Anthropic(api_key=load_api_key(), timeout=TIMEOUT_SECONDS)
        message = self._client.messages.create(
            model=request.model,
            max_tokens=request.max_tokens,
            system=request.system,
            tools=cast(list[ToolParam], request.tools),
            messages=cast(list[MessageParam], request.messages),
            cache_control={"type": "ephemeral"},
        )
        content = [block.model_dump(mode="json", exclude_unset=True) for block in message.content]
        reply = ModelReply(stop_reason=str(message.stop_reason), content=content)
        return reply, _usage(message, self._price)


def _usage(message: Message, price: TokenPrice) -> Usage:
    """Input tokens count fresh, cache-written and cache-read tokens alike."""
    counts = message.usage
    cache_write = counts.cache_creation_input_tokens or 0
    cache_read = counts.cache_read_input_tokens or 0
    cost = (
        counts.input_tokens * price.input
        + cache_write * price.cache_write
        + cache_read * price.cache_read
        + counts.output_tokens * price.output
    ) / TOKENS_PER_PRICE_UNIT
    return Usage(
        input_tokens=counts.input_tokens + cache_write + cache_read,
        output_tokens=counts.output_tokens,
        cost_usd=cost,
    )
