"""Metric definitions: a tag filter plus graders that must all pass."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from evalkit.graders import Grader
from evalkit.models import Case, GradeResult, MetricCount


@dataclass(frozen=True)
class Metric:
    """A named count over the cases selected by `tags`.

    An empty `tags` selects every case; otherwise a case needs at least one of the tags. A case
    passes when every grader in `graders` passed on it. `label` and `show_failures` change only
    how report.md displays the count: with `show_failures` it shows total - passed.
    """

    name: str
    tags: tuple[str, ...]
    graders: tuple[Grader, ...]
    label: str | None = None
    show_failures: bool = False

    def selects(self, case: Case) -> bool:
        return not self.tags or any(tag in case.tags for tag in self.tags)

    @property
    def grader_names(self) -> tuple[str, ...]:
        return tuple(grader.__name__ for grader in self.graders)


def graders_for_case(metrics: Sequence[Metric], case: Case) -> list[Grader]:
    """Each grader needed by some metric that selects `case`, once, in metric order."""
    chosen: dict[str, Grader] = {}
    for metric in metrics:
        if metric.selects(case):
            for grader in metric.graders:
                chosen.setdefault(grader.__name__, grader)
    return list(chosen.values())


def count_metric(
    metric: Metric,
    cases: Sequence[Case],
    grades_by_case: Mapping[str, Sequence[GradeResult]],
    tag: str | None = None,
) -> MetricCount:
    """Count `metric` over `cases`, optionally only those carrying `tag`."""
    selected = [
        case for case in cases if metric.selects(case) and (tag is None or tag in case.tags)
    ]
    passed = sum(1 for case in selected if _passes(metric, grades_by_case.get(case.id, ())))
    return MetricCount(passed=passed, total=len(selected))


def _passes(metric: Metric, grades: Sequence[GradeResult]) -> bool:
    outcome = {grade.grader: grade.passed for grade in grades}
    return all(outcome.get(name, False) for name in metric.grader_names)
