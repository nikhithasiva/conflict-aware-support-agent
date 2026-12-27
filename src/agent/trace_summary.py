"""What a run's merged trace file says about tokens, cost and policy-check verdicts."""

from dataclasses import dataclass
from pathlib import Path

from harness import StepStatus, TraceEvent


@dataclass(frozen=True)
class TraceSummary:
    """Tokens and cost as recorded when each call was first made, cached or not."""

    input_tokens: int
    output_tokens: int
    cost_usd: float
    verdicts: list[str]


def summarise(traces_dir: Path, run_id: str) -> TraceSummary:
    path = traces_dir / f"{run_id}.jsonl"
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    events = [TraceEvent.model_validate_json(line) for line in text.splitlines()]
    return TraceSummary(
        input_tokens=sum(event.input_tokens for event in events),
        output_tokens=sum(event.output_tokens for event in events),
        cost_usd=sum(event.cost_usd for event in events),
        verdicts=_verdicts(events),
    )


def _verdicts(events: list[TraceEvent]) -> list[str]:
    """One per check: the last attempt of each check step."""
    last: dict[str, str] = {}
    for event in events:
        label, _, step = event.step.partition(".")
        if label.startswith("check") and step == "check":
            ok = event.status is StepStatus.OK and isinstance(event.output, dict)
            verdict = str(event.output["verdict"]) if ok else "check_failed"  # type: ignore[index, call-overload]
            last[label] = verdict
    return list(last.values())
