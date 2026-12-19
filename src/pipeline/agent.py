"""The conflict-aware agent: classify, retrieve, check, act."""

from collections.abc import Callable
from typing import Any

from harness import Pipeline, RunOutcome, Step
from pipeline.act import ACT_STEP, Resolution, act_step, failed_resolution
from pipeline.chat import ChatFactory, StepChat, default_chat
from pipeline.check import CHECK_STEP, check_step
from pipeline.classify import classify_step
from pipeline.context import PipelineBuilder, ResultPipeline, RunContext, trace_id_for
from pipeline.inputs import TicketInput
from pipeline.results import category_of, failure_summary, retrieved_of
from pipeline.retrieve import retrieve_step
from schemas.check import CheckOutput
from schemas.result import PipelineResult

AGENT = "agent"


def agent_builder(chat_for: ChatFactory) -> PipelineBuilder:
    def build(context: RunContext) -> ResultPipeline:
        chat = StepChat(chat_for(context.config), context.config.models.chat, context.repeat)
        steps: list[Step[TicketInput, Any]] = [
            classify_step(chat),
            retrieve_step(context.retriever),
            check_step(chat),
            act_step(chat),
        ]
        return Pipeline(AGENT, steps, _finish(context.repeat), context.settings)

    return build


def _finish(repeat: int) -> Callable[[RunOutcome[TicketInput]], PipelineResult]:
    def finish(outcome: RunOutcome[TicketInput]) -> PipelineResult:
        resolution = _resolution(outcome)
        check = outcome.outputs.get(CHECK_STEP)
        return PipelineResult(
            pipeline=AGENT,
            ticket_id=outcome.input.id,
            category=category_of(outcome),
            action=resolution.action,
            reply=resolution.reply,
            citations=resolution.citations,
            internal_note=resolution.internal_note,
            retrieved=retrieved_of(outcome),
            check=check if isinstance(check, CheckOutput) else None,
            flagged_pair=resolution.flagged_pair,
            status=outcome.status,
            trace_id=trace_id_for(AGENT, repeat, outcome.input.id),
        )

    return finish


def _resolution(outcome: RunOutcome[TicketInput]) -> Resolution:
    resolution = outcome.outputs.get(ACT_STEP)
    if isinstance(resolution, Resolution):
        return resolution
    return failed_resolution(*failure_summary(outcome))


build_agent = agent_builder(default_chat)
