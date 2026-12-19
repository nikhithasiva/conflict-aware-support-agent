import json
from pathlib import Path

import pytest
from pydantic import BaseModel

from pipeline.models_adapter import (
    ISOLATION_FLAGS,
    ChatModelError,
    ClaudeCodeChat,
    CommandRequest,
    CommandResult,
    run_subprocess,
)


class Pick(BaseModel):
    colour: str


def envelope(**overrides: object) -> str:
    body: dict[str, object] = {
        "is_error": False,
        "result": "hello",
        "total_cost_usd": 0.0123,
        "usage": {
            "input_tokens": 2,
            "cache_creation_input_tokens": 500,
            "cache_read_input_tokens": 90,
            "output_tokens": 7,
        },
    }
    body.update(overrides)
    return json.dumps(body)


class FakeRunner:
    def __init__(self, result: CommandResult) -> None:
        self.result = result
        self.requests: list[CommandRequest] = []
        self.cwd_existed_during_call = False

    def __call__(self, request: CommandRequest) -> CommandResult:
        self.requests.append(request)
        self.cwd_existed_during_call = request.cwd.is_dir() and not any(request.cwd.iterdir())
        return self.result


def chat_with(
    stdout: str, returncode: int = 0, stderr: str = ""
) -> tuple[ClaudeCodeChat, FakeRunner]:
    runner = FakeRunner(CommandResult(returncode, stdout, stderr))
    return ClaudeCodeChat("some-model", executable="claude", runner=runner), runner


def test_text_reply_and_usage_mapping() -> None:
    chat, _ = chat_with(envelope())
    reply, usage = chat.complete("be brief", "hi")
    assert reply == "hello"
    assert usage.input_tokens == 2 + 500 + 90
    assert usage.output_tokens == 7
    assert usage.cost_usd == 0.0123


def test_request_is_an_argument_list_with_the_prompt_on_stdin_in_an_empty_directory() -> None:
    chat, runner = chat_with(envelope())
    chat.complete("the system text", "the user text")
    [request] = runner.requests
    arguments = list(request.arguments)
    assert arguments[:2] == ["claude", "-p"]
    assert arguments[arguments.index("--model") + 1] == "some-model"
    assert arguments[arguments.index("--system-prompt") + 1] == "the system text"
    assert "the user text" not in arguments
    assert request.stdin == "the user text"
    assert all(flag in arguments for flag in ISOLATION_FLAGS if flag)
    assert "--json-schema" not in arguments
    assert runner.cwd_existed_during_call
    assert not request.cwd.exists()


def test_structured_reply_is_returned_parsed_and_the_schema_is_passed() -> None:
    chat, runner = chat_with(envelope(result="", structured_output={"colour": "red"}))
    reply, _ = chat.complete("s", "u", Pick)
    assert reply == {"colour": "red"}
    arguments = list(runner.requests[0].arguments)
    assert json.loads(arguments[arguments.index("--json-schema") + 1]) == Pick.model_json_schema()


def test_structured_reply_falls_back_to_json_in_the_text() -> None:
    chat, _ = chat_with(envelope(result='{"colour": "blue"}'))
    reply, _ = chat.complete("s", "u", Pick)
    assert reply == {"colour": "blue"}


def test_a_cli_error_flag_raises_with_the_message() -> None:
    chat, _ = chat_with(envelope(is_error=True, result="Not logged in"))
    with pytest.raises(ChatModelError, match="Not logged in"):
        chat.complete("s", "u")


def test_a_non_zero_exit_raises() -> None:
    chat, _ = chat_with("", returncode=1, stderr="boom")
    with pytest.raises(ChatModelError, match="boom"):
        chat.complete("s", "u")


def test_unparsable_output_raises() -> None:
    chat, _ = chat_with("this is not json")
    with pytest.raises(ChatModelError, match="no usable JSON"):
        chat.complete("s", "u")


def test_text_that_is_not_json_raises_when_a_schema_was_requested() -> None:
    chat, _ = chat_with(envelope(result="just words"))
    with pytest.raises(ChatModelError, match="not valid JSON"):
        chat.complete("s", "u", Pick)


def test_a_reply_that_does_not_match_the_schema_raises() -> None:
    chat, _ = chat_with(envelope(structured_output={"colour": 5}))
    with pytest.raises(ChatModelError, match="does not match Pick"):
        chat.complete("s", "u", Pick)


def test_the_real_runner_turns_a_timeout_and_a_missing_program_into_chat_errors(
    tmp_path: Path,
) -> None:
    slow = CommandRequest(["sleep", "5"], "", tmp_path, 0.05)
    with pytest.raises(ChatModelError, match="timed out"):
        run_subprocess(slow)
    missing = CommandRequest(["definitely-not-a-program-xyz"], "", tmp_path, 1.0)
    with pytest.raises(ChatModelError, match="could not start"):
        run_subprocess(missing)


def test_the_real_runner_hides_api_credentials_and_passes_stdin(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "secret")
    request = CommandRequest(
        ["sh", "-c", 'echo "key=[$ANTHROPIC_API_KEY]"; cat'], "from stdin", tmp_path, 5.0
    )
    result = run_subprocess(request)
    assert result.returncode == 0
    assert result.stdout == "key=[]\nfrom stdin"
