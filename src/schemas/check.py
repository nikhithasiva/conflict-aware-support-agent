"""Output of the conflict check: the spec's JSON."""

from enum import StrEnum
from typing import Self

from pydantic import model_validator

from schemas.common import ArticleId, ConflictKind, ContractModel, NonEmptyStr


class Verdict(StrEnum):
    CONSISTENT = "consistent"
    CONFLICT = "conflict"
    NO_COVERAGE = "no_coverage"


class Claim(ContractModel):
    """A claim with the line that supports it. The quote is verified against the passages."""

    article_id: ArticleId
    quote: NonEmptyStr
    claim: NonEmptyStr


class ConflictDetail(ContractModel):
    kind: ConflictKind
    explanation: NonEmptyStr
    likely_stale: ArticleId | None = None


class CheckOutput(ContractModel):
    """The check step's result. `conflict` is present if and only if the verdict is conflict."""

    verdict: Verdict
    claims: list[Claim]
    conflict: ConflictDetail | None = None

    @model_validator(mode="after")
    def _conflict_present_iff_verdict_is_conflict(self) -> Self:
        is_conflict = self.verdict is Verdict.CONFLICT
        if is_conflict and self.conflict is None:
            raise ValueError("conflict is required when verdict is 'conflict'")
        if not is_conflict and self.conflict is not None:
            raise ValueError("conflict must be absent unless verdict is 'conflict'")
        return self
