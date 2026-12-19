"""The single place pipelines are registered, and the adapter that lets evalkit run them.

To add a pipeline, write a builder `(RunContext) -> Pipeline[TicketInput, PipelineResult]`,
import it here and add one entry to `PIPELINE_BUILDERS`.
"""

from collections.abc import Mapping

from pydantic import JsonValue

from evalkit.runner import PipelineFactory
from harness import RunSettings
from pipeline.agent import build_agent
from pipeline.config import Config
from pipeline.context import PipelineBuilder, ResultPipeline, RunContext, trace_id_for
from pipeline.inputs import TicketInput
from pipeline.plain import build_plain
from pipeline.retrieve import Retriever

__all__ = [
    "PIPELINE_BUILDERS",
    "EvalPipeline",
    "PipelineBuilder",
    "ResultPipeline",
    "RunContext",
    "build_factories",
    "trace_id_for",
]

PIPELINE_BUILDERS: dict[str, PipelineBuilder] = {"plain": build_plain, "agent": build_agent}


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
