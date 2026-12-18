"""The single place pipelines are registered, and the adapter that lets evalkit run them.

To add a pipeline, write a builder `(RunContext) -> Pipeline[TicketInput, PipelineResult]`,
import it here and add one entry to `PIPELINE_BUILDERS`.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass

from pydantic import JsonValue

from evalkit.runner import PipelineFactory
from harness import Pipeline, RunSettings
from pipeline.config import Config
from pipeline.inputs import TicketInput
from pipeline.retrieve import Retriever
from schemas.result import PipelineResult

ResultPipeline = Pipeline[TicketInput, PipelineResult]


@dataclass(frozen=True)
class RunContext:
    """What a pipeline builder may use. `repeat` starts at 1 and belongs in model-call params so
    that repeats are independent samples."""

    config: Config
    settings: RunSettings
    retriever: Retriever
    repeat: int


PipelineBuilder = Callable[[RunContext], ResultPipeline]

PIPELINE_BUILDERS: dict[str, PipelineBuilder] = {}


def trace_id_for(pipeline: str, repeat: int, ticket_id: str) -> str:
    return f"{pipeline}-r{repeat}-{ticket_id}"


class EvalPipeline:
    """Makes a harness pipeline satisfy evalkit's `Pipeline` protocol."""

    def __init__(self, name: str, repeat: int, pipeline: ResultPipeline) -> None:
        self._name = name
        self._repeat = repeat
        self._pipeline = pipeline

    def run(self, input: JsonValue) -> tuple[object, str]:  # noqa: A002
        ticket = TicketInput.model_validate(input)
        trace_id = trace_id_for(self._name, self._repeat, ticket.id)
        run = self._pipeline.run(ticket, trace_id=trace_id)
        return run.result, run.trace_id


def build_factories(
    builders: Mapping[str, PipelineBuilder],
    config: Config,
    settings: RunSettings,
    retriever: Retriever,
) -> dict[str, PipelineFactory]:
    """One evalkit factory per registered pipeline: repeat number -> runnable pipeline."""

    def factory_for(name: str, builder: PipelineBuilder) -> PipelineFactory:
        def factory(repeat: int) -> EvalPipeline:
            context = RunContext(config, settings, retriever, repeat)
            return EvalPipeline(name, repeat, builder(context))

        return factory

    return {name: factory_for(name, builder) for name, builder in builders.items()}
