"""Both real pipelines, run against a scripted fake chat model (no CLI, no network)."""

from collections.abc import Callable
from pathlib import Path

import pytest
from pydantic import BaseModel, JsonValue

from harness import Budget, ModelCache, RunSettings, Usage
from pipeline.act import HOLDING_REPLY, ReplyDraft
from pipeline.agent import agent_builder
from pipeline.chat import ChatFactory
from pipeline.classify import CategoryAnswer
from pipeline.config import Config
from pipeline.context import PipelineBuilder, RunContext
from pipeline.dataset import load_split_tickets
from pipeline.embeddings import Embedder
from pipeline.inputs import TicketInput
from pipeline.models_adapter import ChatModelError
from pipeline.plain import PlainAnswer, plain_builder
from pipeline.prompting import PROMPTS_DIRECTORY, load_prompt
from pipeline.retrieve import build_retriever
from schemas.check import CheckOutput
from schemas.common import Action, Category
from schemas.conflict import FlaggedPair
from schemas.result import PipelineResult

REFUND_QUOTE = "Refunds are available within 14 days of purchase."
FAQ_QUOTE = "You can request a refund up to 30 days after you pay."
CONFLICT_CHECK: JsonValue = {
    "verdict": "conflict",
    "claims": [
        {"article_id": "refunds-policy", "quote": REFUND_QUOTE, "claim": "14 days"},
        {"article_id": "billing-faq", "quote": FAQ_QUOTE, "claim": "30 days"},
    ],
    "conflict": {
        "kind": "numeric",
        "explanation": "The windows differ.",
        "likely_stale": "billing-faq",
    },
}
CONSISTENT_CHECK: JsonValue = {
    "verdict": "consistent",
    "claims": [{"article_id": "refunds-policy", "quote": REFUND_QUOTE, "claim": "14 days"}],
}
NO_COVERAGE_CHECK: JsonValue = {"verdict": "no_coverage", "claims": []}
MADE_UP_CHECK: JsonValue = {
    "verdict": "consistent",
    "claims": [{"article_id": "refunds-policy", "quote": "Refunds take 90 days.", "claim": "x"}],
}


class ScriptedChat:
    """Answers by schema type from a script; the last scripted answer repeats."""

    def __init__(self, script: dict[type[BaseModel], list[JsonValue]]) -> None:
        self.script = {schema: list(answers) for schema, answers in script.items()}
        self.calls: list[tuple[str, str, type[BaseModel] | None]] = []

    def complete(
        self, system: str, user: str, schema: type[BaseModel] | None = None
    ) -> tuple[JsonValue, Usage]:
        self.calls.append((system, user, schema))
        if schema is None:
            raise AssertionError("every chat call in these pipelines has a schema")
        answers = self.script[schema]
        answer = answers.pop(0) if len(answers) > 1 else answers[0]
        if isinstance(answer, str) and answer == "RAISE":
            raise ChatModelError("the model is unavailable")
        return answer, Usage(input_tokens=10, output_tokens=5, cost_usd=0.001)

    def count(self, schema: type[BaseModel]) -> int:
        return sum(1 for call in self.calls if call[2] is schema)


def make_script(check: JsonValue = CONSISTENT_CHECK) -> dict[type[BaseModel], list[JsonValue]]:
    return {
        CategoryAnswer: [{"category": "refunds"}],
        CheckOutput: [check],
        ReplyDraft: [{"reply": "Per Refunds policy, refunds are available within 14 days."}],
        PlainAnswer: [{"reply": "Per Refunds policy: 14 days.", "citations": ["refunds-policy"],
                       "answered": True}],
    }  # fmt: skip


class Harness:
    def __init__(self, config: Config, embedder: Embedder, tmp_path: Path) -> None:
        self.config = config
        cache = ModelCache(tmp_path / "chat-cache")
        self.settings = RunSettings(tmp_path / "traces", cache, budget=config.run_budget)
        self.retriever = build_retriever(config, cache, embedder, replay=False)

    def run(
        self, builder: Callable[[ChatFactory], PipelineBuilder], chat: ScriptedChat, text: str,
        ticket_id: str = "d-1", repeat: int = 1,
    ) -> PipelineResult:  # fmt: skip
        context = RunContext(self.config, self.settings, self.retriever, repeat)
        pipeline = builder(lambda _: chat)(context)
        run = pipeline.run(TicketInput(id=ticket_id, text=text), trace_id=f"x-{ticket_id}-{repeat}")
        return run.result


@pytest.fixture
def harness(config: Config, embedder: Embedder, tmp_path: Path) -> Harness:
    return Harness(config, embedder, tmp_path)


TEXT = "Can I get a refund after 20 days?"


def test_consistent_verdict_drafts_a_reply_citing_the_claims(harness: Harness) -> None:
    chat = ScriptedChat(make_script(CONSISTENT_CHECK))
    result = harness.run(agent_builder, chat, TEXT)
    assert result.action is Action.ANSWER
    assert result.reply == "Per Refunds policy, refunds are available within 14 days."
    assert result.citations == ["refunds-policy"]
    assert result.internal_note is None
    assert result.flagged_pair is None
    assert result.check is not None and result.check.verdict.value == "consistent"
    assert result.category is Category.REFUNDS
    assert chat.count(ReplyDraft) == 1
    reply_user_message = next(call[1] for call in chat.calls if call[2] is ReplyDraft)
    assert REFUND_QUOTE in reply_user_message


def test_conflict_verdict_sends_the_holding_reply_with_both_quotes_in_the_note(
    harness: Harness,
) -> None:
    chat = ScriptedChat(make_script(CONFLICT_CHECK))
    result = harness.run(agent_builder, chat, TEXT)
    assert result.action is Action.ESCALATE_CONFLICT
    assert result.reply == HOLDING_REPLY
    assert result.flagged_pair == FlaggedPair.of("refunds-policy", "billing-faq")
    assert result.citations == []
    note = result.internal_note
    assert note is not None
    for expected in (REFUND_QUOTE, FAQ_QUOTE, "refunds-policy", "billing-faq", "Refunds policy",
                     "Billing FAQ", "2025-12-08", "2025-01-21", "numeric", "The windows differ.",
                     "Suggestion only: billing-faq"):  # fmt: skip
        assert expected in note
    assert chat.count(ReplyDraft) == 0


def test_no_coverage_verdict_sends_the_holding_reply_and_a_note(harness: Harness) -> None:
    chat = ScriptedChat(make_script(NO_COVERAGE_CHECK))
    result = harness.run(agent_builder, chat, "Do you have a dark mode?")
    assert result.action is Action.ESCALATE_NO_COVERAGE
    assert result.reply == HOLDING_REPLY
    assert result.internal_note is not None and "No help-centre article" in result.internal_note
    assert result.flagged_pair is None
    assert chat.count(ReplyDraft) == 0


def test_the_holding_reply_is_the_specs_exact_text() -> None:
    assert HOLDING_REPLY == (
        "Thanks for reaching out. I want to make sure you get the right answer, so I’ve passed "
        "this to a teammate who will reply shortly."
    )


def test_a_made_up_quote_triggers_exactly_one_retry_then_check_failed(harness: Harness) -> None:
    chat = ScriptedChat(make_script(MADE_UP_CHECK))
    result = harness.run(agent_builder, chat, TEXT)
    assert chat.count(CheckOutput) == 2
    retry_message = [call[1] for call in chat.calls if call[2] is CheckOutput][1]
    assert "Refunds take 90 days." in retry_message
    assert "REJECTED" in retry_message
    assert result.action is Action.ESCALATE_CHECK_FAILED
    assert result.reply == HOLDING_REPLY
    assert result.internal_note is not None and "check" in result.internal_note
    assert result.check is None
    assert chat.count(ReplyDraft) == 0


def test_a_retry_that_fixes_the_quote_is_accepted(harness: Harness) -> None:
    script = make_script()
    script[CheckOutput] = [MADE_UP_CHECK, CONFLICT_CHECK]
    result = harness.run(agent_builder, ScriptedChat(script), TEXT)
    assert result.action is Action.ESCALATE_CONFLICT


def test_a_failing_chat_model_still_yields_a_valid_escalation(harness: Harness) -> None:
    script = make_script()
    script[CheckOutput] = ["RAISE"]
    result = harness.run(agent_builder, ScriptedChat(script), TEXT)
    assert result.action is Action.ESCALATE_CHECK_FAILED
    assert result.reply == HOLDING_REPLY
    assert result.status.value == "failed"
    assert result.category is Category.REFUNDS


def test_a_run_over_budget_still_yields_a_valid_result(harness: Harness) -> None:
    settings = harness.settings
    harness.settings = RunSettings(
        settings.traces_dir, settings.cache, budget=Budget(max_model_calls=1)
    )
    result = harness.run(agent_builder, ScriptedChat(make_script()), TEXT)
    assert result.status.value == "budget_exceeded"
    assert result.action is Action.ESCALATE_CHECK_FAILED


ANSWERED_CASES = [(True, Action.ANSWER), (False, Action.ESCALATE_NO_COVERAGE)]


@pytest.mark.parametrize(("answered", "action"), ANSWERED_CASES)
def test_the_plain_bot_maps_answered_to_the_action(
    harness: Harness, answered: bool, action: Action
) -> None:
    script = make_script()
    script[PlainAnswer] = [{"reply": "Its own words.", "citations": ["billing-faq"],
                            "answered": answered}]  # fmt: skip
    result = harness.run(plain_builder, ScriptedChat(script), TEXT)
    assert result.action is action
    assert result.reply == "Its own words."
    assert result.citations == ["billing-faq"]
    assert result.check is None
    assert result.flagged_pair is None
    assert result.pipeline == "plain"


def test_the_classify_call_is_shared_between_the_pipelines_through_the_cache(
    harness: Harness,
) -> None:
    plain_chat, agent_chat = ScriptedChat(make_script()), ScriptedChat(make_script())
    harness.run(plain_builder, plain_chat, TEXT)
    harness.run(agent_builder, agent_chat, TEXT)
    assert plain_chat.count(CategoryAnswer) == 1
    assert agent_chat.count(CategoryAnswer) == 0


def test_a_new_repeat_is_a_new_sample(harness: Harness) -> None:
    first, second = ScriptedChat(make_script()), ScriptedChat(make_script())
    harness.run(agent_builder, first, TEXT, repeat=1)
    harness.run(agent_builder, second, TEXT, repeat=2)
    assert second.count(CategoryAnswer) == 1


@pytest.mark.parametrize("builder", [agent_builder, plain_builder])
def test_every_dev_ticket_gives_a_valid_result(
    harness: Harness, config: Config, builder: Callable[[ChatFactory], PipelineBuilder]
) -> None:
    for ticket in load_split_tickets(config, "dev"):
        result = harness.run(builder, ScriptedChat(make_script()), ticket.text, ticket.id)
        assert PipelineResult.model_validate(result.model_dump(mode="json")) == result
        assert result.ticket_id == ticket.id


def test_the_plain_prompt_says_nothing_about_conflicts() -> None:
    text = load_prompt("plain_system").lower()
    for forbidden in ("conflict", "contradict", "disagree", "inconsisten"):
        assert forbidden not in text


def test_the_plain_prompt_files_have_no_corpus_specific_words() -> None:
    for path in PROMPTS_DIRECTORY.glob("*.txt"):
        assert "tallybrook" not in path.read_text().lower()
