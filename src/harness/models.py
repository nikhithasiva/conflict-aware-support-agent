"""Trace and status types for the run harness.

This module imports only the standard library and pydantic, so the harness can be lifted into
other repositories unchanged.
"""

from enum import StrEnum

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    StrictBool,
    StrictFloat,
    StrictInt,
    StrictStr,
)


class StepStatus(StrEnum):
    """Outcome of one attempt at one step."""

    OK = "ok"
    VALIDATION_FAILED = "validation_failed"
    ERROR = "error"
    BUDGET_EXCEEDED = "budget_exceeded"
    REPLAY_MISS = "replay_miss"


class RunStatus(StrEnum):
    """Outcome of a whole pipeline run."""

    COMPLETED = "completed"
    FAILED = "failed"
    BUDGET_EXCEEDED = "budget_exceeded"


class TraceEvent(BaseModel):
    """One line of a JSONL trace: one attempt at one step.

    A step that fails validation and is retried produces two events with attempts 1 and 2.
    Events appear in the file in execution order. One file holds one run, identified by trace_id.
    """

    model_config = ConfigDict(extra="forbid")

    trace_id: StrictStr = Field(min_length=1)
    step: StrictStr = Field(min_length=1)
    input: JsonValue
    output: JsonValue
    duration_ms: StrictFloat = Field(ge=0)
    input_tokens: StrictInt = Field(ge=0)
    output_tokens: StrictInt = Field(ge=0)
    cost_usd: StrictFloat = Field(ge=0)
    cache_hit: StrictBool
    attempt: StrictInt = Field(ge=1)
    status: StepStatus
    error: StrictStr | None
