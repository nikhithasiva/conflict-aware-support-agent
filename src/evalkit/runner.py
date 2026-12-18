"""Run named pipelines over cases, several repeats each, and grade every result."""

from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field, JsonValue, StrictStr

from evalkit.graders import Grader
from evalkit.jsonutil import JsonObject, to_json_object
from evalkit.metrics import Metric, graders_for_case
from evalkit.models import Case, GradeResult


class Pipeline(Protocol):
    """Anything that turns a case input into (result, trace_id).

    The result is a JSON object or a pydantic model.
    """

    def run(self, input: JsonValue) -> tuple[object, str]: ...


PipelineFactory = Callable[[int], Pipeline]


class RunRecord(BaseModel):
    """One pipeline run on one case. `result` is empty and `trace_id` null if the run raised."""

    model_config = ConfigDict(extra="forbid")

    pipeline: StrictStr = Field(min_length=1)
    repeat: int = Field(ge=1)
    case_id: StrictStr = Field(min_length=1)
    result: JsonObject
    trace_id: StrictStr | None
    grades: list[GradeResult]


def run_pipelines(
    factories: Mapping[str, PipelineFactory],
    cases: Sequence[Case],
    metrics: Sequence[Metric],
    repeats: int,
    concurrency: int,
) -> list[RunRecord]:
    """Run every pipeline for repeats 1..`repeats` over `cases`; grade with the graders each
    case needs for `metrics`.

    Records come back ordered by pipeline, repeat, then case order, however the threads finish.
    """
    records: list[RunRecord] = []
    with ThreadPoolExecutor(max_workers=concurrency) as executor:
        for name, factory in factories.items():
            for repeat in range(1, repeats + 1):
                pipeline = factory(repeat)
                run_case = partial(_run_case, pipeline, name, repeat, metrics=metrics)
                records.extend(executor.map(run_case, cases))
    return records


def _run_case(
    pipeline: Pipeline, name: str, repeat: int, case: Case, *, metrics: Sequence[Metric]
) -> RunRecord:
    graders = graders_for_case(metrics, case)
    try:
        raw_result, trace_id = pipeline.run(case.input)
        result = to_json_object(raw_result)
    except Exception as error:  # any pipeline failure is recorded, not raised
        reason = f"pipeline raised {type(error).__name__}: {error}"
        grades = [GradeResult(grader=g.__name__, passed=False, reason=reason) for g in graders]
        return RunRecord(
            pipeline=name, repeat=repeat, case_id=case.id, result={}, trace_id=None, grades=grades
        )
    return RunRecord(
        pipeline=name,
        repeat=repeat,
        case_id=case.id,
        result=result,
        trace_id=trace_id,
        grades=_grade(graders, case, result),
    )


def _grade(graders: Sequence[Grader], case: Case, result: JsonObject) -> list[GradeResult]:
    return [grader(case, result) for grader in graders]
