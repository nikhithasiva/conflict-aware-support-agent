import json
from pathlib import Path

import anthropic
import pytest
from anthropic.types import Message
from pydantic import BaseModel

from pipeline.models_adapter import (
    ISOLATION_FLAGS,
    AnthropicChat,
    ChatModelError,
    ClaudeCodeChat,
    CommandRequest,
    CommandResult,
    TokenPrice,
    load_api_key,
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


PRICE = TokenPrice(input=2.0, output=10.0, cache_write=2.5, cache_read=0.1)


def api_message(text: str, stop_reason: str = "end_turn") -> Message:
    return Message.model_validate(
        {
            "id": "msg_1",
            "type": "message",
            "role": "assistant",
            "model": "some-model",
            "content": [{"type": "text", "text": text}],
            "stop_reason": stop_reason,
            "stop_sequence": None,
            "usage": {
                "input_tokens": 1000,
                "cache_creation_input_tokens": 200,
                "cache_read_input_tokens": 300,
                "output_tokens": 50,
            },
        }
    )


class FakeCreate:
    def __init__(self, outcome: Message | Exception) -> None:
        self.outcome = outcome
        self.requests: list[dict[str, object]] = []

    def __call__(self, **request: object) -> Message:
        self.requests.append(request)
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self.outcome


def api_chat(outcome: Message | Exception) -> tuple[AnthropicChat, FakeCreate]:
    create = FakeCreate(outcome)
    return AnthropicChat("some-model", PRICE, create=create), create


def test_api_structured_reply_usage_and_cost() -> None:
    chat, create = api_chat(api_message('{"colour": "red"}'))

    reply, usage = chat.complete("be brief", "pick", Pick)

    assert reply == {"colour": "red"}
    assert (usage.input_tokens, usage.output_tokens) == (1500, 50)
    assert usage.cost_usd == pytest.approx((1000 * 2 + 200 * 2.5 + 300 * 0.1 + 50 * 10) / 1e6)
    [request] = create.requests
    assert request["model"] == "some-model"
    assert request["system"] == "be brief"
    assert request["messages"] == [{"role": "user", "content": "pick"}]
    schema = request["output_config"]["format"]["schema"]  # type: ignore[index]
    assert schema["additionalProperties"] is False


def test_api_text_reply_sends_no_output_format() -> None:
    chat, create = api_chat(api_message("hello"))
    assert chat.complete("s", "u")[0] == "hello"
    assert create.requests[0]["output_config"] is anthropic.omit


@pytest.mark.parametrize("stop_reason", ["max_tokens", "refusal", "schema_enforcement_failed"])
def test_api_early_stop_is_an_error(stop_reason: str) -> None:
    chat, _ = api_chat(api_message('{"colour": "red"}', stop_reason))
    with pytest.raises(ChatModelError, match=stop_reason):
        chat.complete("s", "u", Pick)


@pytest.mark.parametrize("text", ["not json", '{"size": 1}'])
def test_api_reply_must_match_the_schema(text: str) -> None:
    chat, _ = api_chat(api_message(text))
    with pytest.raises(ChatModelError):
        chat.complete("s", "u", Pick)


def test_api_errors_become_chat_errors() -> None:
    chat, _ = api_chat(anthropic.AnthropicError("boom"))
    with pytest.raises(ChatModelError, match="AnthropicError"):
        chat.complete("s", "u")


def test_api_key_comes_from_the_environment_then_the_env_file(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text('# comment\nOTHER=1\nexport ANTHROPIC_API_KEY="from-file"\n')
    assert load_api_key(env_file, {}) == "from-file"
    assert load_api_key(env_file, {"ANTHROPIC_API_KEY": "from-env"}) == "from-env"
    with pytest.raises(ChatModelError, match="ANTHROPIC_API_KEY is not set"):
        load_api_key(tmp_path / "absent", {})
