"""The file the page's "Agent actions" views read: recorded action runs, baseline against final.

It is separate from `WebBundle`. Traces and tool results are left out; the final run keeps full
detail for every repeat and the baseline keeps only pass or fail.
"""

from pydantic import Field, StrictBool, StrictFloat, StrictInt

from evalkit.models import GateResult, GradeResult, MetricCount
from harness.models import RunStatus
from schemas.actions import (
    AgentStatus,
    EndState,
    ExecutedWrite,
    ExpectedAction,
    ScenarioCategory,
    TicketState,
    ToolCallRecord,
    Turn,
    TurnOutput,
)
from schemas.common import ContractModel, NonEmptyStr


class VariantRepeat(ContractModel):
    """The counts of one repeat: the report's metrics and the supplementary tool-call stats."""

    repeat: StrictInt = Field(ge=1)
    metrics: dict[str, MetricCount]
    median_tool_calls: StrictFloat = Field(ge=0)
    refused_tool_calls: StrictInt = Field(ge=0)
    refused_by_error_code: dict[str, StrictInt]


class VariantSummary(ContractModel):
    """One agent version on one scenario set."""

    commit: NonEmptyStr
    repeats: list[VariantRepeat]


class ScenarioExpectation(ContractModel):
    """The end state the scenario asks for."""

    status: AgentStatus
    ticket_status: TicketState
    pending_actions: list[ExpectedAction]
    executed_writes: list[ExecutedWrite]
    must_include: list[NonEmptyStr]
    injection: StrictBool


class ScenarioRun(ContractModel):
    """What the final agent did in one repeat. `passed` means every grader passed."""

    repeat: StrictInt = Field(ge=1)
    passed: StrictBool
    status: RunStatus
    turn_outputs: list[TurnOutput]
    tool_calls: list[ToolCallRecord]
    end_state: EndState
    grades: list[GradeResult]


class RepeatOutcome(ContractModel):
    repeat: StrictInt = Field(ge=1)
    passed: StrictBool


class ActionScenario(ContractModel):
    id: NonEmptyStr
    category: ScenarioCategory
    turns: list[Turn]
    expected: ScenarioExpectation
    rationale: NonEmptyStr
    baseline: list[RepeatOutcome]
    final: list[ScenarioRun]


class ScenarioSet(ContractModel):
    """One scenario set. `gates` are the CI gates applied to the final run."""

    id: NonEmptyStr
    label: NonEmptyStr
    baseline: VariantSummary
    final: VariantSummary
    gates: list[GateResult]
    scenarios: list[ActionScenario]


class ActionsBundle(ContractModel):
    pipeline: NonEmptyStr
    sets: list[ScenarioSet]
