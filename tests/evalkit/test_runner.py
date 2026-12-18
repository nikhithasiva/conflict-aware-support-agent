import time
from collections.abc import Mapping
from pathlib import Path

from pydantic import BaseModel, JsonValue

from evalkit.metrics import Metric
from evalkit.models import Case
from evalkit.runner import Pipeline, PipelineFactory, run_pipelines


class Answer(BaseModel):
    action: str


class FlakyPipeline:
    def run(self, input: JsonValue) -> tuple[object, str]:
        assert isinstance(input, dict)
        case_id = str(input["id"])
        time.sleep({"c1": 0.05, "c2": 0.02}.get(case_id, 0.0))
        if case_id == "c3":
            raise RuntimeError("model unavailable")
        return Answer(action="answer"), f"t-{case_id}"


def flaky_factory(repeat: int) -> Pipeline:
    return FlakyPipeline()


def test_order_is_deterministic_whatever_the_thread_timing(cases: list[Case]) -> None:
    records = run_pipelines({"p": flaky_factory}, cases, [], repeats=2, concurrency=4)
    assert [(r.repeat, r.case_id) for r in records] == [
        (1, "c1"), (1, "c2"), (1, "c3"), (1, "c4"),
        (2, "c1"), (2, "c2"), (2, "c3"), (2, "c4"),
    ]  # fmt: skip


def test_pipeline_models_are_dumped_as_json_objects(cases: list[Case]) -> None:
    records = run_pipelines({"p": flaky_factory}, cases, [], repeats=1, concurrency=2)
    assert records[0].result == {"action": "answer"}
    assert records[0].trace_id == "t-c1"


def test_a_raising_pipeline_fails_every_grader_for_that_case_and_the_run_continues(
    cases: list[Case], metrics: list[Metric]
) -> None:
    records = run_pipelines({"p": flaky_factory}, cases, metrics, repeats=1, concurrency=2)
    raised = records[2]
    assert raised.trace_id is None
    assert raised.result == {}
    assert [grade.grader for grade in raised.grades] == [
        "not_escalated",
        "must_include",
        "citation_expected",
    ]
    assert all(not grade.passed for grade in raised.grades)
    assert all("RuntimeError: model unavailable" in grade.reason for grade in raised.grades)
    assert len(records) == 4
    assert records[3].trace_id == "t-c4"


def test_each_repeat_gets_its_own_pipeline_numbered_from_one(cases: list[Case]) -> None:
    seen: list[int] = []

    def factory(repeat: int) -> Pipeline:
        seen.append(repeat)
        return FlakyPipeline()

    factories: Mapping[str, PipelineFactory] = {"p": factory}
    run_pipelines(factories, cases, [], repeats=3, concurrency=1)
    assert seen == [1, 2, 3]


def test_only_graders_of_metrics_selecting_the_case_run(
    cases: list[Case], metrics: list[Metric], fake_factories: Mapping[str, PipelineFactory]
) -> None:
    records = run_pipelines(fake_factories, cases, metrics, repeats=1, concurrency=2)
    graders_by_case = {r.case_id: [g.grader for g in r.grades] for r in records[:4]}
    assert graders_by_case["c1"] == ["action_match", "conflict_pair_match"]
    assert graders_by_case["c3"] == ["not_escalated", "must_include", "citation_expected"]


def test_dataset_loader_filters_by_split_and_tags(tmp_path: Path, cases: list[Case]) -> None:
    from evalkit.dataset import load_cases

    dev = cases[0].model_copy(update={"id": "d1", "split": "dev"})
    path = tmp_path / "cases.jsonl"
    path.write_text("\n".join(c.model_dump_json() for c in [*cases, dev]) + "\n\n")
    assert [c.id for c in load_cases(path)] == ["c1", "c2", "c3", "c4", "d1"]
    assert [c.id for c in load_cases(path, split="dev")] == ["d1"]
    assert [c.id for c in load_cases(path, split="test", tags=["clean", "near_conflict"])] == [
        "c3",
        "c4",
    ]
