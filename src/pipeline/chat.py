"""How steps make cached, budgeted chat calls through the harness."""

from collections.abc import Callable
from dataclasses import dataclass

from pydantic import BaseModel, JsonValue

from harness import StepContext
from pipeline.config import ChatBackend, Config
from pipeline.models_adapter import AnthropicChat, ChatModel, ClaudeCodeChat

ChatFactory = Callable[[Config], ChatModel]


def chat_for_backend(config: Config, backend: ChatBackend) -> ChatModel:
    """The one place that turns a backend name into a chat model."""
    if backend == "anthropic":
        return AnthropicChat(config.models.chat, config.models.price_of(config.models.chat))
    return ClaudeCodeChat(config.models.chat)


def default_chat(config: Config) -> ChatModel:
    """The chat model the answer pipelines use."""
    return chat_for_backend(config, config.models.chat_backend)


@dataclass(frozen=True)
class StepChat:
    """A chat model bound to the model id and repeat number of one pipeline run."""

    chat: ChatModel
    model: str
    repeat: int

    def ask[I, M: BaseModel](
        self, context: StepContext[I], system: str, user: str, schema: type[M]
    ) -> M:
        """Ask for a reply shaped like `schema`. The cache key holds the whole prompt (system
        text, user text and schema), the repeat and the attempt, so editing a prompt, resampling
        and retrying each get their own entry."""
        prompt: JsonValue = {"system": system, "user": user, "schema": schema.model_json_schema()}
        response = context.model.call(
            model=self.model,
            prompt=prompt,
            params={"repeat": self.repeat, "attempt": context.attempt},
            perform=lambda: self.chat.complete(system, user, schema),
        )
        return schema.model_validate(response)
