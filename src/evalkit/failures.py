"""Failure review: each failed grade with its trace, read back from the results files."""

import json
from dataclasses import dataclass
from pathlib import Path

from evalkit.jsonutil import JsonObject
from evalkit.results import read_results
from evalkit.traces import read_trace, trace_path

DEFAULT_OUTPUT_LIMIT = 100


@dataclass(frozen=True)
class FailureReview:
    pipeline: str
    repeat: int
    case_id: str
    grader: str
    reason: str
    trace_file: Path | None
    steps: list[str]


def review_failures(
    runs_dir: Path, traces_dir: Path, output_limit: int = DEFAULT_OUTPUT_LIMIT
) -> list[FailureReview]:
    """Every failed grade in the stored results, with a compact rendering of its trace."""
    reviews: list[FailureReview] = []
    for record in read_results(runs_dir):
        file = None if record.trace_id is None else trace_path(traces_dir, record.trace_id)
        steps = _render_steps(file, output_limit)
        reviews.extend(
            FailureReview(
                pipeline=record.pipeline,
                repeat=record.repeat,
                case_id=record.case_id,
                grader=grade.grader,
                reason=grade.reason,
                trace_file=file,
                steps=steps,
            )
            for grade in record.grades
            if not grade.passed
        )
    return reviews


def format_review(review: FailureReview) -> str:
    """Text for printing: a heading, the reason, the trace path and one line per step."""
    heading = f"{review.pipeline} r{review.repeat} {review.case_id} {review.grader}"
    trace = review.trace_file if review.trace_file is not None else "no trace (run raised)"
    return "\n".join([heading, f"  reason: {review.reason}", f"  trace: {trace}", *review.steps])


def _render_steps(file: Path | None, output_limit: int) -> list[str]:
    if file is None:
        return []
    if not file.exists():
        return ["  (trace file not found)"]
    return [_render_step(event, output_limit) for event in read_trace(file)]


def _render_step(event: JsonObject, output_limit: int) -> str:
    output = json.dumps(event.get("output"))
    if len(output) > output_limit:
        output = output[: output_limit - 3] + "..."
    return (
        f"  - {event.get('step')} [{event.get('status')}] attempt {event.get('attempt')}: {output}"
    )
