"""Dataset and report types for the eval harness.

This module imports only the standard library and pydantic, so the eval harness can be lifted
into other repositories unchanged. Counts are always integers; the report never holds a
percentage.
"""

from typing import Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    StrictBool,
    StrictFloat,
    StrictInt,
    StrictStr,
    model_validator,
)

Split = Literal["dev", "test"]
GateDirection = Literal["min", "max"]


class _EvalModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Case(_EvalModel):
    """One dataset case: an input, what is expected, tags for grouping, and its split."""

    id: StrictStr = Field(min_length=1)
    input: JsonValue
    expected: JsonValue
    tags: list[StrictStr]
    split: Split


class GradeResult(_EvalModel):
    """What a grader returns for one case and one result."""

    grader: StrictStr = Field(min_length=1)
    passed: StrictBool
    reason: StrictStr


class MetricCount(_EvalModel):
    """A count out of a total. `passed` is the number of cases the metric's grader passed."""

    passed: StrictInt = Field(ge=0)
    total: StrictInt = Field(ge=0)

    @model_validator(mode="after")
    def _passed_within_total(self) -> Self:
        if self.passed > self.total:
            raise ValueError(f"passed ({self.passed}) exceeds total ({self.total})")
        return self


class RepeatReport(_EvalModel):
    """Counts from one repeat of one pipeline. Repeat numbering starts at 1."""

    repeat: StrictInt = Field(ge=1)
    metrics: dict[str, MetricCount]
    by_tag: dict[str, dict[str, MetricCount]]


class PipelineReport(_EvalModel):
    """Every repeat of one pipeline, plus medians over all of its test tickets."""

    repeats: list[RepeatReport]
    median_cost_usd: StrictFloat = Field(ge=0)
    median_latency_ms: StrictFloat = Field(ge=0)


class GateResult(_EvalModel):
    """One gate check, evaluated on the worst repeat.

    `direction` "min" passes when observed >= threshold; "max" passes when observed <= threshold.
    """

    gate: StrictStr = Field(min_length=1)
    pipeline: StrictStr = Field(min_length=1)
    direction: GateDirection
    threshold: StrictInt
    observed: StrictInt
    out_of: StrictInt = Field(ge=0)
    passed: StrictBool

    @model_validator(mode="after")
    def _passed_matches_threshold(self) -> Self:
        if self.direction == "min":
            met = self.observed >= self.threshold
        else:
            met = self.observed <= self.threshold
        if met != self.passed:
            raise ValueError("passed disagrees with observed, threshold and direction")
        return self


class FailedCase(_EvalModel):
    """A case that failed a grader, with the trace to open for error analysis."""

    pipeline: StrictStr = Field(min_length=1)
    repeat: StrictInt = Field(ge=1)
    case_id: StrictStr = Field(min_length=1)
    grader: StrictStr = Field(min_length=1)
    reason: StrictStr
    trace_id: StrictStr | None


class Report(_EvalModel):
    """The contents of report.json."""

    commit: StrictStr = Field(min_length=1)
    split: Split
    test_runs_so_far: StrictInt = Field(ge=0)
    pipelines: dict[str, PipelineReport]
    gates: list[GateResult]
    failed_cases: list[FailedCase]
