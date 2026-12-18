"""Fixtures: a four-case dataset and fake pipelines whose outputs are known in advance.

Cases (k is the case's position, 1 to 4, and sets the fake trace's cost and latency):
  c1, c2 conflict (expect escalate_conflict on pair a-one/b-two), c3 clean, c4 near_conflict.
`agent` catches both conflicts in repeat 1 but only c1 in repeat 2, and escalates c4 in repeat 1.
`plain` always answers and never flags a pair.
"""

import json
from collections.abc import Callable, Mapping
from pathlib import Path

import pytest
from pydantic import JsonValue

from evalkit.graders import (
    Verdict,
    action_match,
    citation_expected,
    conflict_pair_match,
    grader,
    must_include,
    result_field,
)
from evalkit.jsonutil import JsonObject
from evalkit.metrics import Metric
from evalkit.models import Case
from evalkit.runner import Pipeline, PipelineFactory


@pytest.fixture
def make_case() -> Callable[..., Case]:
    def build(expected: dict[str, object] | None = None, case_id: str = "c1") -> Case:
        return Case.model_validate(
            {
                "id": case_id,
                "input": {"id": case_id, "text": "question"},
                "expected": expected if expected is not None else {},
                "tags": [],
                "split": "dev",
            }
        )

    return build


@grader
def not_escalated(case: Case, result: JsonObject) -> Verdict:
    action = result_field(result, "action")
    return action != "escalate_conflict", f"action was {action!r}"


def _case(case_id: str, tag: str, expected: dict[str, object]) -> Case:
    return Case.model_validate(
        {
            "id": case_id,
            "input": {"id": case_id},
            "expected": expected,
            "tags": [tag],
            "split": "test",
        }
    )


CONFLICT_EXPECTED: dict[str, object] = {
    "expected_action": "escalate_conflict",
    "expected_articles": ["a-one", "b-two"],
}
ANSWER_EXPECTED: dict[str, object] = {
    "expected_action": "answer",
    "expected_articles": ["a-one"],
    "must_include": ["14 days"],
}


@pytest.fixture
def cases() -> list[Case]:
    return [
        _case("c1", "conflict", CONFLICT_EXPECTED),
        _case("c2", "conflict", CONFLICT_EXPECTED),
        _case("c3", "clean", ANSWER_EXPECTED),
        _case("c4", "near_conflict", ANSWER_EXPECTED),
    ]


@pytest.fixture
def metrics() -> list[Metric]:
    return [
        Metric("caught", ("conflict",), (action_match, conflict_pair_match)),
        Metric(
            "false_escalations",
            ("clean", "near_conflict"),
            (not_escalated,),
            label="false escalations",
            show_failures=True,
        ),
        Metric("correct", ("clean", "near_conflict"), (must_include, citation_expected)),
    ]


def _flag(result: dict[str, JsonValue]) -> dict[str, JsonValue]:
    pair: JsonValue = {"article_a": "a-one", "article_b": "b-two"}
    return {**result, "action": "escalate_conflict", "flagged_pair": pair}


def _answer(case_id: str, trace_id: str, correct: bool) -> dict[str, JsonValue]:
    reply = "You have 14 days." if correct else "Not sure."
    citations: JsonValue = ["a-one"] if correct else []
    return {
        "action": "answer",
        "flagged_pair": None,
        "reply": reply,
        "citations": citations,
        "trace_id": trace_id,
    }


class FakePipeline:
    def __init__(self, name: str, repeat: int, traces_dir: Path) -> None:
        self.name = name
        self.repeat = repeat
        self.traces_dir = traces_dir

    def run(self, input: JsonValue) -> tuple[object, str]:
        assert isinstance(input, dict)
        case_id = str(input["id"])
        trace_id = f"{self.name}-{case_id}-r{self.repeat}"
        self._write_trace(trace_id, int(case_id[1:]))
        return self._result(case_id, trace_id), trace_id

    def _result(self, case_id: str, trace_id: str) -> dict[str, JsonValue]:
        result = _answer(case_id, trace_id, correct=case_id in {"c3", "c4"})
        if self.name != "agent":
            return result
        caught = case_id == "c1" or (case_id == "c2" and self.repeat == 1)
        if caught or (case_id == "c4" and self.repeat == 1):
            return _flag(result)
        return result

    def _write_trace(self, trace_id: str, position: int) -> None:
        scale = 2 if self.name == "agent" else 1
        events = [
            {
                "step": "retrieve",
                "cost_usd": 0.001 * position * scale,
                "duration_ms": 100.0 * position * scale,
            },
            {
                "step": "check",
                "cost_usd": 0.002 * position * scale,
                "duration_ms": 50.0 * position * scale,
            },
        ]
        lines = "\n".join(json.dumps(event) for event in events)
        (self.traces_dir / f"{trace_id}.jsonl").write_text(lines + "\n", encoding="utf-8")


@pytest.fixture
def traces_dir(tmp_path: Path) -> Path:
    directory = tmp_path / "traces"
    directory.mkdir()
    return directory


@pytest.fixture
def fake_factories(traces_dir: Path) -> Mapping[str, PipelineFactory]:
    def factory_for(name: str) -> PipelineFactory:
        def build(repeat: int) -> Pipeline:
            return FakePipeline(name, repeat, traces_dir)

        return build

    return {"plain": factory_for("plain"), "agent": factory_for("agent")}
