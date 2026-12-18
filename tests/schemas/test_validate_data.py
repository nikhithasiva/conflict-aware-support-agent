import shutil
from datetime import date
from pathlib import Path

import pytest

from schemas.article import Article
from schemas.common import Action, Category, ConflictKind, Split
from schemas.conflict import (
    Contradiction,
    ContradictionSide,
    NearConflict,
    NearConflictSide,
)
from schemas.ticket import Ticket, TicketGroup
from schemas.validate_data import (
    DEFAULT_DATA_DIRECTORY,
    build_review_sheet,
    check_article_files,
    check_articles,
    check_ground_truth_counts,
    check_quotes,
    check_ticket_expectations,
    check_ticket_group_counts,
    check_ticket_ids,
    check_ticket_references,
    find_problems,
    load_articles,
    main,
)

LONG_BODY = "## First\n\n" + "word " * 100 + "\n\n## Second\n\n" + "word " * 100


def make_article(article_id: str = "refunds-policy", body: str = LONG_BODY) -> Article:
    return Article(
        id=article_id,
        title="Title",
        category=Category.REFUNDS,
        updated=date(2025, 1, 1),
        body=body,
    )


def make_contradiction(
    quote_a: str = "Refunds are available within 14 days.",
    quote_b: str = "Refunds are available within 30 days.",
    contradiction_id: str = "c-01",
    split: Split = Split.TEST,
    kind: ConflictKind = ConflictKind.NUMERIC,
) -> Contradiction:
    return Contradiction(
        id=contradiction_id,
        kind=kind,
        split=split,
        side_a=ContradictionSide(
            article_id="refunds-policy", quote=quote_a, claim="14", values=["14 days"]
        ),
        side_b=ContradictionSide(
            article_id="billing-faq", quote=quote_b, claim="30", values=["30 days"]
        ),
        likely_stale=None,
    )


def make_ticket(
    ticket_id: str = "t-001",
    group: TicketGroup = TicketGroup.CLEAN,
    split: Split = Split.TEST,
    expected_articles: list[str] | None = None,
    must_include: list[str] | None = None,
    conflict_id: str | None = None,
    text: str | None = None,
) -> Ticket:
    expected_action = {
        TicketGroup.CONFLICT: Action.ESCALATE_CONFLICT,
        TicketGroup.NO_COVERAGE: Action.ESCALATE_NO_COVERAGE,
    }.get(group, Action.ANSWER)
    return Ticket(
        id=ticket_id,
        text=text or f"question {ticket_id}",
        category=Category.REFUNDS,
        expected_action=expected_action,
        conflict_id=conflict_id,
        expected_articles=["refunds-policy"] if expected_articles is None else expected_articles,
        must_include=["word"] if must_include is None else must_include,
        split=split,
        group=group,
    )


def test_real_data_passes() -> None:
    dataset, problems = find_problems(DEFAULT_DATA_DIRECTORY)
    assert problems == []
    assert len(dataset.articles) == 40


def test_main_prints_group_counts_and_exits_zero(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([]) == 0
    output = capsys.readouterr().out
    assert "conflict/near_conflict/clean/no_coverage: 10/6/20/4 (total 40)" in output
    assert "dev tickets" in output
    assert "(total 12)" in output


def test_main_lists_problems_and_exits_one_for_empty_directory(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["--data-dir", str(tmp_path)]) == 1
    output = capsys.readouterr().out
    assert "expected 40 articles, found 0" in output
    assert "conflicts.json" in output


def test_review_sheet_option_writes_the_sheet(tmp_path: Path) -> None:
    data_copy = tmp_path / "data"
    shutil.copytree(DEFAULT_DATA_DIRECTORY, data_copy)
    (data_copy / "REVIEW.md").unlink(missing_ok=True)
    assert main(["--data-dir", str(data_copy), "--review-sheet"]) == 0
    assert (data_copy / "REVIEW.md").read_text(encoding="utf-8").startswith("# Review sheet")


def test_made_up_quote_is_reported() -> None:
    articles = [make_article("refunds-policy"), make_article("billing-faq")]
    contradiction = make_contradiction(quote_a="This sentence is not in the article.")
    problems = check_quotes(articles, [contradiction], [])
    assert len(problems) == 2
    assert "c-01" in problems[0]
    assert "This sentence is not in the article." in problems[0]


def test_quote_present_word_for_word_passes() -> None:
    body = LONG_BODY + "\n\nRefunds are available within 14 days."
    articles = [make_article("refunds-policy", body), make_article("billing-faq", body)]
    contradiction = make_contradiction(quote_b="Refunds are available within 14 days.")
    assert check_quotes(articles, [contradiction], []) == []


def test_near_conflict_quote_is_checked() -> None:
    near_conflict = NearConflict(
        id="n-01",
        split=Split.TEST,
        side_a=NearConflictSide(article_id="refunds-policy", quote="missing quote"),
        side_b=NearConflictSide(article_id="nonexistent", quote="other"),
        condition="plan",
    )
    problems = check_quotes([make_article()], [], [near_conflict])
    assert any("missing quote" in problem for problem in problems)
    assert any("nonexistent does not exist" in problem for problem in problems)


def test_wrong_ticket_group_count_is_reported() -> None:
    test_tickets = [make_ticket(f"t-{index:03}") for index in range(40)]
    problems = check_ticket_group_counts(test_tickets, [])
    assert "expected 10 conflict test tickets, found 0" in problems
    assert "expected 20 clean test tickets, found 40" in problems
    assert "expected 12 dev tickets, found 0" in problems


def test_wrong_contradiction_counts_are_reported() -> None:
    problems = check_ground_truth_counts([make_contradiction()], [])
    assert "expected 10 test contradictions, found 1" in problems
    assert "expected 3 dev contradictions, found 0" in problems
    assert "expected 2 stale test contradictions, found 0" in problems
    assert "expected 6 near-conflicts, found 0" in problems


def test_reused_article_pair_is_reported() -> None:
    contradictions = [make_contradiction("c-01"), make_contradiction("c-02")]
    problems = check_ground_truth_counts(contradictions, [])
    assert any("used by more than one contradiction" in problem for problem in problems)


def test_article_length_and_headings_are_checked() -> None:
    short = make_article("short-one", "## Only\n\nfew words")
    no_headings = make_article("flat-one", "word " * 200)
    problems = check_articles([short, no_headings])
    assert any("short-one: body has 4 words" in problem for problem in problems)
    assert any("flat-one: has 0 headings" in problem for problem in problems)
    assert "expected 40 articles, found 2" in problems


def test_file_name_must_match_id(tmp_path: Path) -> None:
    (tmp_path / "wrong-name.md").write_text(
        "---\nid: right-name\ntitle: T\ncategory: billing\nupdated: 2025-01-01\n---\n\n## A\n",
        encoding="utf-8",
    )
    load_problems: list[str] = []
    articles = load_articles(tmp_path, load_problems)
    assert load_problems == []
    assert check_article_files(tmp_path, articles) == [
        "right-name: file name must be right-name.md"
    ]


def test_invalid_front_matter_is_reported(tmp_path: Path) -> None:
    (tmp_path / "bad.md").write_text(
        "---\nid: bad\ntitle: T\ncategory: nonsense\nupdated: 2025-01-01\n---\n\ntext\n",
        encoding="utf-8",
    )
    (tmp_path / "none.md").write_text("no front matter", encoding="utf-8")
    problems: list[str] = []
    assert load_articles(tmp_path, problems) == []
    assert any(problem.startswith("bad.md: category") for problem in problems)
    assert any(problem.startswith("none.md: missing front matter") for problem in problems)


def test_duplicate_ticket_ids_across_files_are_reported() -> None:
    problems = check_ticket_ids(
        [make_ticket("t-001")], [make_ticket("t-001", split=Split.DEV, text="other")]
    )
    assert "duplicate ticket id t-001" in problems


def test_ticket_in_wrong_file_is_reported() -> None:
    problems = check_ticket_ids([make_ticket("t-001", split=Split.DEV)], [])
    assert "t-001: in the test file but split is dev" in problems


def test_unknown_references_are_reported() -> None:
    ticket = make_ticket(
        group=TicketGroup.CONFLICT,
        expected_articles=["refunds-policy", "ghost-article"],
        must_include=[],
        conflict_id="c-99",
    )
    problems = check_ticket_references([ticket], [make_article()], [make_contradiction()])
    assert "t-001: expected article ghost-article does not exist" in problems
    assert "t-001: conflict_id c-99 does not exist" in problems


def test_conflict_ticket_must_point_at_the_pair_and_matching_split() -> None:
    ticket = make_ticket(
        group=TicketGroup.CONFLICT,
        expected_articles=["refunds-policy", "billing-faq"],
        must_include=[],
        conflict_id="c-01",
        split=Split.DEV,
    )
    contradiction = make_contradiction()
    articles = [make_article("refunds-policy"), make_article("billing-faq")]
    assert check_ticket_references([ticket], articles, [contradiction]) == [
        "t-001: split dev differs from c-01"
    ]
    wrong_pair = make_ticket(
        group=TicketGroup.CONFLICT,
        expected_articles=["refunds-policy"],
        must_include=[],
        conflict_id="c-01",
    )
    assert check_ticket_references([wrong_pair], articles, [contradiction]) == [
        "t-001: expected_articles must be the pair of c-01"
    ]


def test_must_include_missing_from_expected_articles_is_reported() -> None:
    ticket = make_ticket(must_include=["WORD", "absent phrase"])
    problems = check_ticket_expectations([ticket], [make_article()])
    assert problems == ["t-001: must_include 'absent phrase' is in none of the expected articles"]


def test_answerable_ticket_needs_must_include_and_articles() -> None:
    ticket = make_ticket(must_include=[], expected_articles=[])
    problems = check_ticket_expectations([ticket], [make_article()])
    assert "t-001: answerable ticket has no must_include" in problems
    assert "t-001: answerable ticket has no expected_articles" in problems


def test_no_coverage_ticket_must_have_no_articles() -> None:
    ticket = make_ticket(group=TicketGroup.NO_COVERAGE, must_include=[])
    problems = check_ticket_expectations([ticket], [make_article()])
    assert problems == ["t-001: no_coverage ticket must have empty expected_articles"]


def test_review_sheet_lists_every_planted_item_with_tickets() -> None:
    dataset, problems = find_problems(DEFAULT_DATA_DIRECTORY)
    assert problems == []
    sheet = build_review_sheet(dataset)
    for contradiction in dataset.contradictions:
        assert f"### {contradiction.id}:" in sheet
        assert contradiction.side_a.quote in sheet
    for near_conflict in dataset.near_conflicts:
        assert f"### {near_conflict.id}:" in sheet
        assert near_conflict.condition in sheet
    refund_ticket = next(ticket for ticket in dataset.tickets if ticket.id == "t-017")
    assert refund_ticket.text in sheet
