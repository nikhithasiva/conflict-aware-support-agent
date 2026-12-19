"""The plain bot: classify, retrieve, answer from the passages with a citation. No check step."""

from collections.abc import Callable
from typing import Any

from harness import Pipeline, RunOutcome, Step, StepContext
from pipeline.act import Resolution, failed_resolution
from pipeline.chat import ChatFactory, StepChat, default_chat
from pipeline.check import retrieved_passages
from pipeline.classify import classify_step
from pipeline.context import PipelineBuilder, ResultPipeline, RunContext, trace_id_for
from pipeline.inputs import TicketInput
from pipeline.prompting import load_prompt, ticket_and_passages
from pipeline.results import category_of, failure_summary, retrieved_of
from pipeline.retrieve import retrieve_step
from schemas.common import Action, ArticleId, ContractModel, NonEmptyStr
from schemas.result import PipelineResult

PLAIN = "plain"
ANSWER_STEP = "answer"


class PlainAnswer(ContractModel):
    reply: NonEmptyStr
    citations: list[ArticleId]
    answered: bool


def plain_builder(chat_for: ChatFactory) -> PipelineBuilder:
    def build(context: RunContext) -> ResultPipeline:
        chat = StepChat(chat_for(context.config), context.config.models.chat, context.repeat)
        steps: list[Step[TicketInput, Any]] = [
            classify_step(chat),
            retrieve_step(context.retriever),
            _answer_step(chat),
        ]
        return Pipeline(PLAIN, steps, _finish(context.repeat), context.settings)

    return build


def _answer_step(chat: StepChat) -> Step[TicketInput, PlainAnswer]:
    def run(context: StepContext[TicketInput]) -> PlainAnswer:
        user = ticket_and_passages(context.input.text, retrieved_passages(context))
        return chat.ask(context, load_prompt("plain_system"), user, PlainAnswer)

    return Step(ANSWER_STEP, run)


def _finish(repeat: int) -> Callable[[RunOutcome[TicketInput]], PipelineResult]:
    def finish(outcome: RunOutcome[TicketInput]) -> PipelineResult:
        resolution = _resolution(outcome)
        return PipelineResult(
            pipeline=PLAIN,
            ticket_id=outcome.input.id,
            category=category_of(outcome),
            action=resolution.action,
            reply=resolution.reply,
            citations=resolution.citations,
            internal_note=resolution.internal_note,
            retrieved=retrieved_of(outcome),
            check=None,
            flagged_pair=None,
            status=outcome.status,
            trace_id=trace_id_for(PLAIN, repeat, outcome.input.id),
        )

    return finish


def _resolution(outcome: RunOutcome[TicketInput]) -> Resolution:
    answer = outcome.outputs.get(ANSWER_STEP)
    if not isinstance(answer, PlainAnswer):
        return failed_resolution(*failure_summary(outcome))
    action = Action.ANSWER if answer.answered else Action.ESCALATE_NO_COVERAGE
    return Resolution(
        action=action,
        reply=answer.reply,
        citations=answer.citations,
        internal_note=None,
        flagged_pair=None,
    )


build_plain = plain_builder(default_chat)
