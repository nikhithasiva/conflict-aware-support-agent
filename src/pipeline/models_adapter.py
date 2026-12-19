"""The chat-model boundary: a `ChatModel` protocol and its Claude Code CLI implementation.

Every pipeline step talks to a `ChatModel`; nothing else in the repository knows how a model is
reached. To use the Anthropic API instead, add another class with the same `complete` method
here and change the one place that builds the model (`pipeline.chat.default_chat`).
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

from pydantic import BaseModel, ConfigDict, JsonValue, ValidationError

from harness import Usage

DEFAULT_TIMEOUT_SECONDS = 180.0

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
