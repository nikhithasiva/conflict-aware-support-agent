"""What a pipeline builder is given, and the names every pipeline shares."""

from collections.abc import Callable
from dataclasses import dataclass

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


def trace_id_for(pipeline: str, repeat: int, ticket_id: str) -> str:
    return f"{pipeline}-r{repeat}-{ticket_id}"
