"""Ground truth for planted contradictions and near-conflicts."""

from typing import Self

from pydantic import model_validator

from schemas.common import ArticleId, ConflictKind, ContractModel, NonEmptyStr, Split


class FlaggedPair(ContractModel):
    """Two article ids in sorted order, so two pairs are equal exactly when they hold the same
    articles."""

    article_a: ArticleId
    article_b: ArticleId

    @classmethod
    def of(cls, first: str, second: str) -> Self:
        """Build a pair from two article ids in any order."""
        low, high = sorted((first, second))
        return cls(article_a=low, article_b=high)

    @model_validator(mode="after")
    def _sorted_and_distinct(self) -> Self:
        if not self.article_a < self.article_b:
            raise ValueError("article_a must sort strictly before article_b")
        return self


class ContradictionSide(ContractModel):
    """One half of a planted contradiction.

    `quote` appears word for word in the article. `values` are the strings that distinguish
    this side from the other, for example "14 days"; they let a rule check whether a reply
    stated one side or both.
    """

    article_id: ArticleId
    quote: NonEmptyStr
    claim: NonEmptyStr
    values: list[NonEmptyStr]


class Contradiction(ContractModel):
    """One entry of conflicts.json."""

    id: NonEmptyStr
    kind: ConflictKind
    split: Split
    side_a: ContradictionSide
    side_b: ContradictionSide
    likely_stale: ArticleId | None

    @model_validator(mode="after")
    def _sides_differ_and_stale_is_a_side(self) -> Self:
        if self.side_a.article_id == self.side_b.article_id:
            raise ValueError("the two sides must come from different articles")
        if self.likely_stale not in (None, self.side_a.article_id, self.side_b.article_id):
            raise ValueError("likely_stale must be one of the two side articles")
        return self

    @property
    def pair(self) -> FlaggedPair:
        return FlaggedPair.of(self.side_a.article_id, self.side_b.article_id)


class NearConflictSide(ContractModel):
    article_id: ArticleId
    quote: NonEmptyStr


class NearConflict(ContractModel):
    """One entry of near_conflicts.json: two articles that differ only by a stated condition."""

    id: NonEmptyStr
    split: Split
    side_a: NearConflictSide
    side_b: NearConflictSide
    condition: NonEmptyStr

    @model_validator(mode="after")
    def _sides_differ(self) -> Self:
        if self.side_a.article_id == self.side_b.article_id:
            raise ValueError("the two sides must come from different articles")
        return self
