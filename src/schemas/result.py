"""The result both pipelines return for one ticket."""

from typing import Self

from pydantic import model_validator

from harness.models import RunStatus
from schemas.article import Passage
from schemas.check import CheckOutput
from schemas.common import Action, ArticleId, Category, ContractModel, NonEmptyStr
from schemas.conflict import FlaggedPair


class PipelineResult(ContractModel):
    """What `Pipeline.run` produced for one ticket.

    `pipeline` is "plain" or "agent". `category` is null only when the run ended before the
    classify step finished. `citations` are article ids. `check` is null for the plain bot and
    when no check ran. `flagged_pair` is set if and only if `action` is escalate_conflict.
    `reply` is the customer-facing text; for every escalation it is the fixed holding reply.
    """

    pipeline: NonEmptyStr
    ticket_id: NonEmptyStr
    category: Category | None
    action: Action
    reply: NonEmptyStr
    citations: list[ArticleId]
    internal_note: NonEmptyStr | None
    retrieved: list[Passage]
    check: CheckOutput | None
    flagged_pair: FlaggedPair | None
    status: RunStatus
    trace_id: NonEmptyStr

    @model_validator(mode="after")
    def _flagged_pair_iff_conflict_escalation(self) -> Self:
        is_conflict_escalation = self.action is Action.ESCALATE_CONFLICT
        if is_conflict_escalation != (self.flagged_pair is not None):
            raise ValueError("flagged_pair must be set if and only if action is escalate_conflict")
        return self
