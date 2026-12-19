"""Shared pieces of building a `PipelineResult` from whatever a run produced."""

from harness import RunOutcome
from pipeline.classify import CLASSIFY_STEP
from pipeline.inputs import TicketInput
from pipeline.retrieve import RETRIEVE_STEP
from schemas.article import Passage
from schemas.common import Category


def category_of(outcome: RunOutcome[TicketInput]) -> Category | None:
    category = outcome.outputs.get(CLASSIFY_STEP)
    return category if isinstance(category, Category) else None


def retrieved_of(outcome: RunOutcome[TicketInput]) -> list[Passage]:
    retrieved = outcome.outputs.get(RETRIEVE_STEP)
    if not isinstance(retrieved, list):
        return []
    return [passage for passage in retrieved if isinstance(passage, Passage)]


def failure_summary(outcome: RunOutcome[TicketInput]) -> tuple[str, str]:
    """The failing step and why, for the internal note of an escalation after a failed run."""
    if outcome.failure is None:
        return "unknown", "the run did not produce a result"
    return outcome.failure.step, outcome.failure.reason
