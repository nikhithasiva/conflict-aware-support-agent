"""A scripted model in place of the API. No network."""

import json
from collections.abc import Callable

from agent.model import ModelReply, ModelRequest
from agent.runner import Script
from harness import Usage
from schemas.actions import AgentOutput, Turn
from store.seed import DEFAULT_SEED_PATH

CLOCK = "2026-06-06T10:00:00Z"
Reply = ModelReply | Callable[[ModelRequest], ModelReply]


def tool_use(*calls: tuple[str, dict[str, object]]) -> ModelReply:
    content = [
        {"type": "tool_use", "id": f"toolu_{name}_{n}", "name": name, "input": arguments}
        for n, (name, arguments) in enumerate(calls)
    ]
    return ModelReply.model_validate({"stop_reason": "tool_use", "content": content})


def answer(arguments: object) -> ModelReply:
    return tool_use(("submit_answer", arguments))  # type: ignore[arg-type]


def said(text: str, stop_reason: str = "end_turn") -> ModelReply:
    return ModelReply(stop_reason=stop_reason, content=[{"type": "text", "text": text}])


def final(reply: str, status: str = "answered", actions: object = None) -> ModelReply:
    output = {"reply": reply, "status": status, "actions_reported": actions or []}
    return answer(AgentOutput.model_validate(output).model_dump(mode="json"))


def results_of(request: ModelRequest) -> list[dict[str, object]]:
    """The parsed payloads of every tool result in the request, oldest first."""
    payloads = []
    for message in request.messages:
        content = message["content"]
        if isinstance(content, list):
            payloads += [
                json.loads(str(block["content"]))
                for block in content
                if isinstance(block, dict)
                and block.get("type") == "tool_result"
                and str(block["content"]).startswith("{")
            ]
    return payloads


class ScriptedModel:
    """Plays its replies in order. A callable reply is built from the request it answers."""

    def __init__(self, *replies: Reply) -> None:
        self.replies = list(replies)
        self.requests: list[ModelRequest] = []

    def create(self, request: ModelRequest) -> tuple[ModelReply, Usage]:
        self.requests.append(request)
        reply = self.replies.pop(0)
        built = reply(request) if callable(reply) else reply
        return built, Usage(input_tokens=10, output_tokens=5, cost_usd=0.0001)


def script(*turns: Turn, ticket_id: str = "tk-001", clock: str = CLOCK) -> Script:
    return Script("case", DEFAULT_SEED_PATH, ticket_id, clock, list(turns))
