"""The chat-model boundary: a `ChatModel` protocol and its two implementations.

Every pipeline step talks to a `ChatModel`; nothing else in the repository knows how a model is
reached. `ClaudeCodeChat` goes through the Claude Code CLI, `AnthropicChat` through the Anthropic
API; `pipeline.chat.chat_for_backend` is the one place that chooses between them.
"""

import json
import os
import shutil
import subprocess
import tempfile
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import anthropic
from anthropic.types import Message, MessageParam, OutputConfigParam
from pydantic import BaseModel, ConfigDict, Field, JsonValue, ValidationError

from harness import Usage

DEFAULT_TIMEOUT_SECONDS = 180.0
DEFAULT_MAX_TOKENS = 8000
API_KEY_VARIABLE = "ANTHROPIC_API_KEY"
DEFAULT_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"
TOKENS_PER_PRICE_UNIT = 1_000_000

# Together these cut the per-call input overhead from about 11,500 tokens (Claude Code's own
# tool definitions, memory and MCP servers) to about 600. Each flag is needed: `--tools ""`
# removes the built-in tools, `--strict-mcp-config` the account's MCP connectors,
# `--setting-sources ""` user/project settings and hooks, `--disable-slash-commands` the skills.
# `--bare` would be smaller still but cannot use the subscription login.
ISOLATION_FLAGS: tuple[str, ...] = (
    "--tools",
    "",
    "--strict-mcp-config",
    "--disable-slash-commands",
    "--setting-sources",
    "",
    "--no-session-persistence",
    "--safe-mode",
)

# Variables that would make the CLI bill an API account instead of the subscription login.
_API_CREDENTIAL_VARIABLES = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")


class ChatModelError(Exception):
    """A chat call failed: the process, the CLI, or the shape of what came back."""


class ChatModel(Protocol):
    def complete(
        self, system: str, user: str, schema: type[BaseModel] | None = None
    ) -> tuple[JsonValue, Usage]:
        """One single-turn call. With a `schema` the reply is JSON that validates against it and
        is returned parsed; without one the reply is the model's text. Raises `ChatModelError`."""
        ...


@dataclass(frozen=True)
class CommandRequest:
    arguments: Sequence[str]
    stdin: str
    cwd: Path
    timeout_seconds: float


@dataclass(frozen=True)
class CommandResult:
    returncode: int
    stdout: str
    stderr: str


CommandRunner = Callable[[CommandRequest], CommandResult]


def run_subprocess(request: CommandRequest) -> CommandResult:
    """Run the command as an argument list (never a shell string) with the prompt on stdin."""
    try:
        completed = subprocess.run(
            list(request.arguments),
            input=request.stdin,
            capture_output=True,
            text=True,
            cwd=request.cwd,
            timeout=request.timeout_seconds,
            env=_subscription_environment(os.environ),
            check=False,
        )
    except subprocess.TimeoutExpired as error:
        raise ChatModelError(f"claude timed out after {request.timeout_seconds:g}s") from error
    except OSError as error:
        raise ChatModelError(f"could not start claude: {error}") from error
    return CommandResult(completed.returncode, completed.stdout, completed.stderr)


def _subscription_environment(environment: Mapping[str, str]) -> dict[str, str]:
    return {
        name: value for name, value in environment.items() if name not in _API_CREDENTIAL_VARIABLES
    }


class _CliModel(BaseModel):
    model_config = ConfigDict(extra="ignore")


class _CliUsage(_CliModel):
    input_tokens: int = 0
    cache_creation_input_tokens: int = 0
    cache_read_input_tokens: int = 0
    output_tokens: int = 0


class _CliEnvelope(_CliModel):
    """The part of `claude -p --output-format json` that this adapter reads."""

    is_error: bool
    result: str | None = None
    structured_output: JsonValue = None
    total_cost_usd: float = 0.0
    usage: _CliUsage = _CliUsage()


class ClaudeCodeChat:
    """Chat through the Claude Code CLI, on the user's subscription login.

    Each call is one turn with no tools, run in a fresh empty directory so that no project
    CLAUDE.md, settings, hooks or plugins can reach the prompt.
    """

    def __init__(
        self,
        model: str,
        *,
        executable: str | None = None,
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
        runner: CommandRunner = run_subprocess,
    ) -> None:
        self._model = model
        self._executable = executable if executable is not None else _find_claude()
        self._timeout_seconds = timeout_seconds
        self._runner = runner

    def complete(
        self, system: str, user: str, schema: type[BaseModel] | None = None
    ) -> tuple[JsonValue, Usage]:
        with tempfile.TemporaryDirectory(prefix="claude-chat-") as empty_directory:
            request = CommandRequest(
                self._arguments(system, schema), user, Path(empty_directory), self._timeout_seconds
            )
            result = self._runner(request)
        envelope = _parse_envelope(result)
        return _reply(envelope, schema), _usage(envelope)

    def _arguments(self, system: str, schema: type[BaseModel] | None) -> list[str]:
        arguments = [
            self._executable,
            "-p",
            "--output-format",
            "json",
            "--model",
            self._model,
            "--system-prompt",
            system,
            *ISOLATION_FLAGS,
        ]
        if schema is not None:
            arguments += ["--json-schema", json.dumps(schema.model_json_schema())]
        return arguments


def _find_claude() -> str:
    on_path = shutil.which("claude")
    if on_path is not None:
        return on_path
    return str(Path.home() / ".local" / "bin" / "claude")


def _parse_envelope(result: CommandResult) -> _CliEnvelope:
    try:
        envelope = _CliEnvelope.model_validate_json(result.stdout)
    except ValidationError as error:
        detail = result.stderr.strip() or result.stdout.strip()[:500]
        raise ChatModelError(
            f"claude exited with {result.returncode} and gave no usable JSON: {detail}"
        ) from error
    if envelope.is_error or result.returncode != 0:
        raise ChatModelError(
            f"claude failed (exit {result.returncode}): {envelope.result or result.stderr.strip()}"
        )
    return envelope


def _reply(envelope: _CliEnvelope, schema: type[BaseModel] | None) -> JsonValue:
    if schema is None:
        if envelope.result is None:
            raise ChatModelError("claude returned no text")
        return envelope.result
    value = envelope.structured_output
    if value is None:
        value = _json_from_text(envelope.result)
    return _matching(value, schema)


def _matching(value: JsonValue, schema: type[BaseModel]) -> JsonValue:
    try:
        schema.model_validate(value)
    except ValidationError as error:
        raise ChatModelError(f"reply does not match {schema.__name__}: {error}") from error
    return value


def _json_from_text(text: str | None) -> JsonValue:
    if text is None:
        raise ChatModelError("claude returned neither structured output nor text")
    try:
        parsed: JsonValue = json.loads(text)
    except json.JSONDecodeError as error:
        raise ChatModelError(f"reply is not valid JSON: {text[:200]!r}") from error
    return parsed


def _usage(envelope: _CliEnvelope) -> Usage:
    """Input tokens count fresh, cache-written and cache-read tokens alike. `cost_usd` is the
    CLI's notional list-price figure: on a subscription nothing is actually charged."""
    counts = envelope.usage
    return Usage(
        input_tokens=(
            counts.input_tokens
            + counts.cache_creation_input_tokens
            + counts.cache_read_input_tokens
        ),
        output_tokens=counts.output_tokens,
        cost_usd=envelope.total_cost_usd,
    )


class TokenPrice(BaseModel):
    """List price of one model, in US dollars per million tokens."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    input: float = Field(ge=0)
    output: float = Field(ge=0)
    cache_write: float = Field(ge=0)
    cache_read: float = Field(ge=0)


class MessageCreator(Protocol):
    """The one SDK call `AnthropicChat` makes: `client.messages.create` without streaming."""

    def __call__(
        self,
        *,
        model: str,
        max_tokens: int,
        system: str,
        messages: list[MessageParam],
        output_config: OutputConfigParam | anthropic.Omit,
    ) -> Message: ...


def load_api_key(
    env_file: Path = DEFAULT_ENV_FILE, environment: Mapping[str, str] = os.environ
) -> str:
    """The API key from the environment, else from the `.env` file. The value is never logged."""
    key = environment.get(API_KEY_VARIABLE) or _read_env_file(env_file).get(API_KEY_VARIABLE)
    if not key:
        raise ChatModelError(
            f"{API_KEY_VARIABLE} is not set: export it or add it to the .env file "
            "at the repository root"
        )
    return key


def _read_env_file(path: Path) -> dict[str, str]:
    """`NAME=value` lines; blank lines and comments are skipped, surrounding quotes removed."""
    if not path.is_file():
        return {}
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        name, separator, value = line.strip().removeprefix("export ").partition("=")
        if separator and not name.startswith("#"):
            values[name.strip()] = value.strip().strip("'\"")
    return values


class AnthropicChat:
    """Chat through the Anthropic API, with structured output validated by pydantic.

    The client and the key are only loaded on the first call. `cost_usd` is computed from list
    prices and the token counts the API reports.
    """

    def __init__(
        self,
        model: str,
        price: TokenPrice,
        *,
        max_tokens: int = DEFAULT_MAX_TOKENS,
        create: MessageCreator | None = None,
    ) -> None:
        self._model = model
        self._price = price
        self._max_tokens = max_tokens
        self._create = create

    def complete(
        self, system: str, user: str, schema: type[BaseModel] | None = None
    ) -> tuple[JsonValue, Usage]:
        message = self._request(system, user, schema)
        if message.stop_reason != "end_turn":
            raise ChatModelError(f"the model stopped early: {message.stop_reason}")
        text = "".join(block.text for block in message.content if block.type == "text")
        reply = text if schema is None else _matching(_json_from_text(text), schema)
        return reply, _api_usage(message, self._price)

    def _request(self, system: str, user: str, schema: type[BaseModel] | None) -> Message:
        output_config: OutputConfigParam | anthropic.Omit = anthropic.omit
        if schema is not None:
            json_schema = anthropic.transform_schema(schema)
            output_config = {"format": {"type": "json_schema", "schema": json_schema}}
        try:
            if self._create is None:
                self._create = _api_creator(load_api_key())
            return self._create(
                model=self._model,
                max_tokens=self._max_tokens,
                system=system,
                messages=[{"role": "user", "content": user}],
                output_config=output_config,
            )
        except anthropic.AnthropicError as error:
            raise ChatModelError(f"{type(error).__name__}: {error}") from error


def _api_creator(api_key: str) -> MessageCreator:
    client = anthropic.Anthropic(api_key=api_key, timeout=DEFAULT_TIMEOUT_SECONDS)

    def create(
        *,
        model: str,
        max_tokens: int,
        system: str,
        messages: list[MessageParam],
        output_config: OutputConfigParam | anthropic.Omit,
    ) -> Message:
        return client.messages.create(
            model=model,
            max_tokens=max_tokens,
            system=system,
            messages=messages,
            output_config=output_config,
        )

    return create


def _api_usage(message: Message, price: TokenPrice) -> Usage:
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
