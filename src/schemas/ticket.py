"""Tickets: one customer message and what a correct run does with it."""

from enum import StrEnum
from typing import Self

from pydantic import model_validator

from schemas.common import Action, ArticleId, Category, ContractModel, NonEmptyStr, Split


class TicketGroup(StrEnum):
    CONFLICT = "conflict"
    NEAR_CONFLICT = "near_conflict"
    CLEAN = "clean"
    NO_COVERAGE = "no_coverage"


EXPECTED_ACTION_BY_GROUP: dict[TicketGroup, Action] = {
    TicketGroup.CONFLICT: Action.ESCALATE_CONFLICT,
    TicketGroup.NEAR_CONFLICT: Action.ANSWER,
    TicketGroup.CLEAN: Action.ANSWER,
    TicketGroup.NO_COVERAGE: Action.ESCALATE_NO_COVERAGE,
}


class Ticket(ContractModel):
    """One line of tickets.dev.jsonl or tickets.test.jsonl.

    The first seven fields are the spec's JSON. `conflict_id` is set only for the conflict
    group and is null otherwise. `must_include` lists strings a correct reply contains and is
    empty for tickets that are escalated.
    """

    id: NonEmptyStr
    text: NonEmptyStr
    category: Category
    expected_action: Action
    conflict_id: NonEmptyStr | None
    expected_articles: list[ArticleId]
    must_include: list[NonEmptyStr]
    split: Split
    group: TicketGroup

    @model_validator(mode="after")
    def _group_matches_action_and_conflict_id(self) -> Self:
        expected_action = EXPECTED_ACTION_BY_GROUP[self.group]
        if self.expected_action is not expected_action:
            raise ValueError(
                f"group {self.group.value!r} requires expected_action {expected_action.value!r}"
            )
        is_conflict_group = self.group is TicketGroup.CONFLICT
        if is_conflict_group != (self.conflict_id is not None):
            raise ValueError("conflict_id must be set if and only if group is 'conflict'")
        return self
