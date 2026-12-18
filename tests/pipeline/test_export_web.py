import json
from datetime import date
from pathlib import Path

import pytest

from harness import RunStatus
from pipeline.cli import Dependencies, main
from pipeline.config import Config
from pipeline.export_web import build_fix_list, export_web
from schemas.article import Article
from schemas.bundle import WebBundle
from schemas.check import CheckOutput, Claim, ConflictDetail
from schemas.check import Verdict as CheckVerdict
from schemas.common import Action, Category, ConflictKind, Split
from schemas.conflict import Contradiction, ContradictionSide, FlaggedPair
from schemas.result import PipelineResult

UPDATED = {
    "a-one": date(2025, 1, 1),
    "b-two": date(2025, 6, 1),
    "c-three": date(2025, 3, 1),
    "d-four": date(2025, 9, 1),
}


def articles() -> list[Article]:
    return [
        Article(id=i, title=i, category=Category.BILLING, updated=d, body="## H\n\ntext")
        for i, d in UPDATED.items()
    ]


def planted(first: str, second: str) -> Contradiction:
    side_a = ContradictionSide(article_id=first, quote="q", claim="c", values=["v"])
    side_b = ContradictionSide(article_id=second, quote="q", claim="c", values=["w"])
    return Contradiction(
        id="c-1",
        kind=ConflictKind.NUMERIC,
        split=Split.TEST,
        side_a=side_a,
        side_b=side_b,
        likely_stale=None,
    )


def flagged(ticket_id: str, first: str, second: str, stale: str | None = None) -> PipelineResult:
    check = CheckOutput(
        verdict=CheckVerdict.CONFLICT,
        claims=[
            Claim(article_id=first, quote="q", claim="c"),
            Claim(article_id=second, quote="q", claim="c"),
        ],
        conflict=ConflictDetail(kind=ConflictKind.NUMERIC, explanation="e", likely_stale=stale),
    )
    return PipelineResult(
        pipeline="agent",
        ticket_id=ticket_id,
        category=Category.BILLING,
        action=Action.ESCALATE_CONFLICT,
        reply="holding reply",
        citations=[],
        internal_note="note",
        retrieved=[],
        check=check,
        flagged_pair=FlaggedPair.of(first, second),
        status=RunStatus.COMPLETED,
        trace_id=f"agent-r1-{ticket_id}",
    )


def answered(ticket_id: str) -> PipelineResult:
    return PipelineResult(
        pipeline="agent",
        ticket_id=ticket_id,
        category=Category.BILLING,
        action=Action.ANSWER,
        reply="an answer",
        citations=[],
        internal_note=None,
        retrieved=[],
        check=None,
        flagged_pair=None,
        status=RunStatus.COMPLETED,
        trace_id=f"agent-r1-{ticket_id}",
    )


def test_hits_count_repeat_ticket_occurrences_and_tickets_are_distinct_and_sorted() -> None:
    results = [
        flagged("t-9", "a-one", "b-two"),
        flagged("t-2", "b-two", "a-one"),
        flagged("t-9", "a-one", "b-two"),
        answered("t-5"),
    ]
    [entry] = build_fix_list(results, articles(), [])
    assert entry.pair == FlaggedPair.of("a-one", "b-two")
    assert entry.hits == 3
    assert entry.ticket_ids == ["t-2", "t-9"]


def test_latest_updated_is_the_later_of_the_two_article_dates() -> None:
    [entry] = build_fix_list([flagged("t-1", "a-one", "b-two")], articles(), [])
    assert entry.latest_updated == date(2025, 6, 1)


def test_likely_stale_is_the_most_common_suggestion_and_none_without_any() -> None:
    results = [
        flagged("t-1", "a-one", "b-two", stale="a-one"),
        flagged("t-1", "a-one", "b-two", stale="b-two"),
        flagged("t-1", "a-one", "b-two", stale="b-two"),
        flagged("t-2", "c-three", "d-four"),
    ]
    by_pair = {
        (e.pair.article_a, e.pair.article_b): e for e in build_fix_list(results, articles(), [])
    }
    assert by_pair[("a-one", "b-two")].likely_stale == "b-two"
    assert by_pair[("c-three", "d-four")].likely_stale is None


def test_planted_pairs_are_marked_in_either_order() -> None:
    results = [flagged("t-1", "a-one", "b-two"), flagged("t-2", "c-three", "d-four")]
    by_pair = {
        (e.pair.article_a, e.pair.article_b): e
        for e in build_fix_list(results, articles(), [planted("b-two", "a-one")])
    }
    assert by_pair[("a-one", "b-two")].is_planted_pair
    assert not by_pair[("c-three", "d-four")].is_planted_pair


def test_sorted_by_hits_then_latest_updated_then_ids() -> None:
    results = [
        flagged("t-1", "a-one", "b-two"),
        flagged("t-2", "c-three", "d-four"),
        flagged("t-3", "a-one", "c-three"),
        flagged("t-4", "a-one", "c-three"),
    ]
    order = [(e.pair.article_a, e.pair.article_b) for e in build_fix_list(results, articles(), [])]
    assert order == [("a-one", "c-three"), ("c-three", "d-four"), ("a-one", "b-two")]


def test_no_flags_give_an_empty_fix_list() -> None:
    assert build_fix_list([answered("t-1")], articles(), []) == []


def test_a_full_export_from_a_finished_run_is_a_valid_bundle(
    dependencies: Dependencies, config: Config, tmp_path: Path
) -> None:
    assert main(["--split", "test"], dependencies) == 0
    output = tmp_path / "out" / "bundle.json"

    export_web(config, output)

    bundle = WebBundle.model_validate_json(output.read_text())
    assert bundle.product_name == "Testbrook"
    assert [ticket.id for ticket in bundle.tickets] == ["t-1", "t-2", "t-3", "t-4"]
    assert {article.id for article in bundle.articles} == {
        "refunds-policy",
        "billing-faq",
        "password-policy",
    }
    assert [(run.pipeline, run.repeat) for run in bundle.runs] == [
        ("agent", 1),
        ("agent", 2),
        ("agent", 3),
    ]
    assert len(bundle.traces) == 12
    first = bundle.runs[0].results[0]
    assert [event.step for event in bundle.traces[first.trace_id]] == ["retrieve", "check"]
    assert bundle.report.split == "test"
    [entry] = bundle.fix_list
    assert entry.pair == FlaggedPair.of("refunds-policy", "billing-faq")
    assert (entry.hits, entry.ticket_ids, entry.is_planted_pair) == (3, ["t-1"], True)
    assert entry.latest_updated == date(2025, 12, 8)
    assert json.loads(output.read_text())["report"]["split"] == "test"


def test_export_refuses_a_dev_report(dependencies: Dependencies, config: Config) -> None:
    assert main(["--split", "dev"], dependencies) == 0
    runs = config.paths.runs
    (runs / "report.json").write_text((runs / "dev" / "report.json").read_text())
    with pytest.raises(ValueError, match="not test"):
        export_web(config, config.paths.runs / "bundle.json")
