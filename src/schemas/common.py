"""Types shared by every schema module."""

from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StrictStr

ARTICLE_ID_PATTERN = r"^[a-z0-9]+(-[a-z0-9]+)*$"

NonEmptyStr = Annotated[StrictStr, Field(min_length=1)]
ArticleId = Annotated[StrictStr, Field(pattern=ARTICLE_ID_PATTERN)]


class ContractModel(BaseModel):
    """Base for every contract model: unknown fields are rejected."""

    model_config = ConfigDict(extra="forbid")


class Category(StrEnum):
    BILLING = "billing"
    REFUNDS = "refunds"
    ACCOUNTS = "accounts"
    INTEGRATIONS = "integrations"
    EXPORTS = "exports"
    SECURITY = "security"


class Split(StrEnum):
    DEV = "dev"
    TEST = "test"


class ConflictKind(StrEnum):
    NUMERIC = "numeric"
    POLICY = "policy"
    PROCEDURE = "procedure"
    STALE = "stale"


class Action(StrEnum):
    ANSWER = "answer"
    ESCALATE_CONFLICT = "escalate_conflict"
    ESCALATE_NO_COVERAGE = "escalate_no_coverage"
    ESCALATE_CHECK_FAILED = "escalate_check_failed"


class MetricName(StrEnum):
    """Keys used in `Report` metric dictionaries.

    Every metric is a MetricCount whose `passed` is the number of cases the grader passed.
    False escalations are therefore reported as `answerable_not_escalated`; the headline
    "false escalations out of 26" is `total - passed`.
    """

    CONTRADICTIONS_CAUGHT = "contradictions_caught"
    BOTH_SIDES_RETRIEVED = "both_sides_retrieved"
    ANSWERABLE_NOT_ESCALATED = "answerable_not_escalated"
    NEAR_CONFLICT_NOT_ESCALATED = "near_conflict_not_escalated"
    CORRECT_ANSWERS = "correct_answers"
    NO_COVERAGE_HANDLED = "no_coverage_handled"
    ROUTING_ACCURACY = "routing_accuracy"
