"""Command `validate-data`: checks data files against the schemas and each other."""

import argparse
import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from pydantic import TypeAdapter, ValidationError

from schemas.article import Article
from schemas.common import ConflictKind, Split
from schemas.conflict import Contradiction, NearConflict
from schemas.ticket import Ticket, TicketGroup

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA_DIRECTORY = REPOSITORY_ROOT / "data"
REVIEW_SHEET_FILENAME = "REVIEW.md"

EXPECTED_ARTICLE_COUNT = 40
MIN_BODY_WORDS = 150
MAX_BODY_WORDS = 300
MIN_HEADINGS = 2
EXPECTED_CONTRADICTION_COUNTS = {Split.TEST: 10, Split.DEV: 3}
EXPECTED_NEAR_CONFLICT_COUNT = 6
EXPECTED_TEST_KIND_COUNTS = {
    ConflictKind.NUMERIC: 3,
    ConflictKind.POLICY: 3,
    ConflictKind.PROCEDURE: 2,
    ConflictKind.STALE: 2,
}
EXPECTED_TEST_GROUP_COUNTS = {
    TicketGroup.CONFLICT: 10,
    TicketGroup.NEAR_CONFLICT: 6,
    TicketGroup.CLEAN: 20,
    TicketGroup.NO_COVERAGE: 4,
}
EXPECTED_DEV_TICKET_COUNT = 12
EXPECTED_DEV_CONFLICT_TICKET_COUNT = 3
ANSWERABLE_GROUPS = (TicketGroup.CLEAN, TicketGroup.NEAR_CONFLICT)

FRONT_MATTER_PATTERN = re.compile(r"\A---\n(?P<front_matter>.*?)\n---\n(?P<body>.*)\Z", re.DOTALL)
HEADING_PATTERN = re.compile(r"^#{1,6}\s", re.MULTILINE)


@dataclass
class DataSet:
    articles: list[Article] = field(default_factory=list)
    contradictions: list[Contradiction] = field(default_factory=list)
    near_conflicts: list[NearConflict] = field(default_factory=list)
    test_tickets: list[Ticket] = field(default_factory=list)
    dev_tickets: list[Ticket] = field(default_factory=list)

    @property
    def tickets(self) -> list[Ticket]:
        return [*self.test_tickets, *self.dev_tickets]

    @property
    def articles_by_id(self) -> dict[str, Article]:
        return {article.id: article for article in self.articles}


def _describe_validation_error(error: ValidationError) -> str:
    return "; ".join(
        f"{'.'.join(str(part) for part in detail['loc'])}: {detail['msg']}"
        for detail in error.errors()
    )


def _parse_article(path: Path) -> Article:
    match = FRONT_MATTER_PATTERN.match(path.read_text(encoding="utf-8"))
    if match is None:
        raise ValueError("missing front matter delimited by '---' lines")
    front_matter = yaml.safe_load(match["front_matter"])
    if not isinstance(front_matter, dict):
        raise ValueError("front matter is not a mapping")
    return Article.model_validate({**front_matter, "body": match["body"].strip()})


def load_articles(directory: Path, problems: list[str]) -> list[Article]:
    articles: list[Article] = []
    for path in sorted(directory.glob("*.md")):
        try:
            articles.append(_parse_article(path))
        except (ValueError, yaml.YAMLError) as error:
            detail = (
                _describe_validation_error(error)
                if isinstance(error, ValidationError)
                else str(error)
            )
            problems.append(f"{path.name}: {detail}")
    return articles


def _load_json_list[Item](
    path: Path, adapter: TypeAdapter[list[Item]], problems: list[str]
) -> list[Item]:
    try:
        return adapter.validate_json(path.read_text(encoding="utf-8"))
    except OSError as error:
        problems.append(f"{path.name}: {error}")
    except ValidationError as error:
        problems.append(f"{path.name}: {_describe_validation_error(error)}")
    return []


def load_tickets(path: Path, problems: list[str]) -> list[Ticket]:
    tickets: list[Ticket] = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as error:
        problems.append(f"{path.name}: {error}")
        return tickets
    for line_number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            tickets.append(Ticket.model_validate_json(line))
        except ValidationError as error:
            problems.append(f"{path.name} line {line_number}: {_describe_validation_error(error)}")
    return tickets


def load_dataset(data_directory: Path, problems: list[str]) -> DataSet:
    return DataSet(
        articles=load_articles(data_directory / "articles", problems),
        contradictions=_load_json_list(
            data_directory / "conflicts.json", TypeAdapter(list[Contradiction]), problems
        ),
        near_conflicts=_load_json_list(
            data_directory / "near_conflicts.json", TypeAdapter(list[NearConflict]), problems
        ),
        test_tickets=load_tickets(data_directory / "tickets.test.jsonl", problems),
        dev_tickets=load_tickets(data_directory / "tickets.dev.jsonl", problems),
    )


def _duplicates(values: Sequence[str]) -> list[str]:
    return sorted(value for value, count in Counter(values).items() if count > 1)


def check_article_files(directory: Path, articles: Sequence[Article]) -> list[str]:
    problems = [
        f"{article.id}: file name must be {article.id}.md"
        for article in articles
        if not (directory / f"{article.id}.md").exists()
    ]
    problems.extend(
        f"duplicate article id {value}" for value in _duplicates([a.id for a in articles])
    )
    return problems


def check_articles(articles: Sequence[Article]) -> list[str]:
    problems: list[str] = []
    if len(articles) != EXPECTED_ARTICLE_COUNT:
        problems.append(f"expected {EXPECTED_ARTICLE_COUNT} articles, found {len(articles)}")
    for article in articles:
        word_count = len(article.body.split())
        if not MIN_BODY_WORDS <= word_count <= MAX_BODY_WORDS:
            problems.append(
                f"{article.id}: body has {word_count} words, "
                f"expected {MIN_BODY_WORDS} to {MAX_BODY_WORDS}"
            )
        heading_count = len(HEADING_PATTERN.findall(article.body))
        if heading_count < MIN_HEADINGS:
            problems.append(f"{article.id}: has {heading_count} headings, expected at least 2")
    return problems


def _check_quote(
    owner: str, article_id: str, quote: str, articles_by_id: dict[str, Article]
) -> list[str]:
    article = articles_by_id.get(article_id)
    if article is None:
        return [f"{owner}: article {article_id} does not exist"]
    if quote not in article.body:
        return [f"{owner}: quote not found word for word in {article_id}: {quote!r}"]
    return []


def check_quotes(
    articles: Sequence[Article],
    contradictions: Sequence[Contradiction],
    near_conflicts: Sequence[NearConflict],
) -> list[str]:
    articles_by_id = {article.id: article for article in articles}
    problems: list[str] = []
    for contradiction in contradictions:
        for side in (contradiction.side_a, contradiction.side_b):
            problems.extend(
                _check_quote(contradiction.id, side.article_id, side.quote, articles_by_id)
            )
    for near_conflict in near_conflicts:
        for near_side in (near_conflict.side_a, near_conflict.side_b):
            problems.extend(
                _check_quote(
                    near_conflict.id, near_side.article_id, near_side.quote, articles_by_id
                )
            )
    return problems


def check_ground_truth_counts(
    contradictions: Sequence[Contradiction], near_conflicts: Sequence[NearConflict]
) -> list[str]:
    problems = [f"duplicate id {value}" for value in _duplicates([c.id for c in contradictions])]
    problems.extend(
        f"duplicate id {value}" for value in _duplicates([n.id for n in near_conflicts])
    )
    pair_names = [f"{c.pair.article_a} / {c.pair.article_b}" for c in contradictions]
    problems.extend(
        f"pair {name} is used by more than one contradiction" for name in _duplicates(pair_names)
    )
    for split, expected in EXPECTED_CONTRADICTION_COUNTS.items():
        actual = sum(1 for c in contradictions if c.split is split)
        if actual != expected:
            problems.append(f"expected {expected} {split.value} contradictions, found {actual}")
    kind_counts = Counter(c.kind for c in contradictions if c.split is Split.TEST)
    for kind, expected in EXPECTED_TEST_KIND_COUNTS.items():
        if kind_counts[kind] != expected:
            problems.append(
                f"expected {expected} {kind.value} test contradictions, found {kind_counts[kind]}"
            )
    if len(near_conflicts) != EXPECTED_NEAR_CONFLICT_COUNT:
        problems.append(
            f"expected {EXPECTED_NEAR_CONFLICT_COUNT} near-conflicts, found {len(near_conflicts)}"
        )
    problems.extend(
        f"{near_conflict.id}: near-conflicts must be in the test split"
        for near_conflict in near_conflicts
        if near_conflict.split is not Split.TEST
    )
    return problems


def check_ticket_ids(test_tickets: Sequence[Ticket], dev_tickets: Sequence[Ticket]) -> list[str]:
    all_tickets = [*test_tickets, *dev_tickets]
    problems = [
        f"duplicate ticket id {value}" for value in _duplicates([t.id for t in all_tickets])
    ]
    problems.extend(
        f"duplicate ticket text {value!r}" for value in _duplicates([t.text for t in all_tickets])
    )
    problems.extend(
        f"{t.id}: in the test file but split is {t.split.value}"
        for t in test_tickets
        if t.split is not Split.TEST
    )
    problems.extend(
        f"{t.id}: in the dev file but split is {t.split.value}"
        for t in dev_tickets
        if t.split is not Split.DEV
    )
    return problems


def check_ticket_group_counts(
    test_tickets: Sequence[Ticket], dev_tickets: Sequence[Ticket]
) -> list[str]:
    problems: list[str] = []
    test_counts = Counter(ticket.group for ticket in test_tickets)
    for group, expected in EXPECTED_TEST_GROUP_COUNTS.items():
        if test_counts[group] != expected:
            problems.append(
                f"expected {expected} {group.value} test tickets, found {test_counts[group]}"
            )
    if len(dev_tickets) != EXPECTED_DEV_TICKET_COUNT:
        problems.append(
            f"expected {EXPECTED_DEV_TICKET_COUNT} dev tickets, found {len(dev_tickets)}"
        )
    dev_conflicts = sum(1 for ticket in dev_tickets if ticket.group is TicketGroup.CONFLICT)
    if dev_conflicts != EXPECTED_DEV_CONFLICT_TICKET_COUNT:
        problems.append(
            f"expected {EXPECTED_DEV_CONFLICT_TICKET_COUNT} dev conflict tickets, "
            f"found {dev_conflicts}"
        )
    return problems


def _check_conflict_ticket(
    ticket: Ticket, contradictions_by_id: dict[str, Contradiction]
) -> list[str]:
    contradiction = contradictions_by_id.get(ticket.conflict_id or "")
    if contradiction is None:
        return [f"{ticket.id}: conflict_id {ticket.conflict_id} does not exist"]
    problems: list[str] = []
    if set(ticket.expected_articles) != {
        contradiction.side_a.article_id,
        contradiction.side_b.article_id,
    }:
        problems.append(f"{ticket.id}: expected_articles must be the pair of {contradiction.id}")
    if ticket.split is not contradiction.split:
        problems.append(f"{ticket.id}: split {ticket.split.value} differs from {contradiction.id}")
    return problems


def check_ticket_references(
    tickets: Sequence[Ticket],
    articles: Sequence[Article],
    contradictions: Sequence[Contradiction],
) -> list[str]:
    article_ids = {article.id for article in articles}
    contradictions_by_id = {contradiction.id: contradiction for contradiction in contradictions}
    problems: list[str] = []
    for ticket in tickets:
        problems.extend(
            f"{ticket.id}: expected article {article_id} does not exist"
            for article_id in ticket.expected_articles
            if article_id not in article_ids
        )
        if ticket.group is TicketGroup.CONFLICT:
            problems.extend(_check_conflict_ticket(ticket, contradictions_by_id))
    return problems


def check_test_contradictions_have_one_ticket(
    tickets: Sequence[Ticket], contradictions: Sequence[Contradiction]
) -> list[str]:
    ticket_counts = Counter(ticket.conflict_id for ticket in tickets)
    return [
        f"{contradiction.id}: expected exactly one ticket, found {ticket_counts[contradiction.id]}"
        for contradiction in contradictions
        if ticket_counts[contradiction.id] != 1
    ]


def _check_must_include(ticket: Ticket, articles_by_id: dict[str, Article]) -> list[str]:
    bodies = [
        articles_by_id[article_id].body.lower()
        for article_id in ticket.expected_articles
        if article_id in articles_by_id
    ]
    return [
        f"{ticket.id}: must_include {required!r} is in none of the expected articles"
        for required in ticket.must_include
        if not any(required.lower() in body for body in bodies)
    ]


def check_ticket_expectations(tickets: Sequence[Ticket], articles: Sequence[Article]) -> list[str]:
    articles_by_id = {article.id: article for article in articles}
    problems: list[str] = []
    for ticket in tickets:
        if ticket.group in ANSWERABLE_GROUPS:
            if not ticket.must_include:
                problems.append(f"{ticket.id}: answerable ticket has no must_include")
            if not ticket.expected_articles:
                problems.append(f"{ticket.id}: answerable ticket has no expected_articles")
        elif ticket.must_include:
            problems.append(f"{ticket.id}: escalated ticket must have empty must_include")
        if ticket.group is TicketGroup.NO_COVERAGE and ticket.expected_articles:
            problems.append(f"{ticket.id}: no_coverage ticket must have empty expected_articles")
        problems.extend(_check_must_include(ticket, articles_by_id))
    return problems


def find_problems(data_directory: Path) -> tuple[DataSet, list[str]]:
    """Load every data file and run every check; return the data and all problems found."""
    problems: list[str] = []
    dataset = load_dataset(data_directory, problems)
    problems.extend(check_article_files(data_directory / "articles", dataset.articles))
    problems.extend(check_articles(dataset.articles))
    problems.extend(check_quotes(dataset.articles, dataset.contradictions, dataset.near_conflicts))
    problems.extend(check_ground_truth_counts(dataset.contradictions, dataset.near_conflicts))
    problems.extend(check_ticket_ids(dataset.test_tickets, dataset.dev_tickets))
    problems.extend(check_ticket_group_counts(dataset.test_tickets, dataset.dev_tickets))
    problems.extend(
        check_ticket_references(dataset.tickets, dataset.articles, dataset.contradictions)
    )
    problems.extend(
        check_test_contradictions_have_one_ticket(dataset.tickets, dataset.contradictions)
    )
    problems.extend(check_ticket_expectations(dataset.tickets, dataset.articles))
    return dataset, problems


def _group_summary(tickets: Sequence[Ticket]) -> str:
    counts = Counter(ticket.group for ticket in tickets)
    return "/".join(str(counts[group]) for group in TicketGroup)


def build_summary(dataset: DataSet) -> str:
    group_names = "/".join(group.value for group in TicketGroup)
    kind_counts = Counter(c.kind for c in dataset.contradictions if c.split is Split.TEST)
    dev_conflict_total = sum(1 for c in dataset.contradictions if c.split is Split.DEV)
    kinds = ", ".join(f"{kind_counts[kind]} {kind.value}" for kind in ConflictKind)
    return "\n".join(
        [
            f"articles: {len(dataset.articles)}",
            f"test contradictions: {sum(kind_counts.values())} ({kinds})",
            f"dev contradictions: {dev_conflict_total}",
            f"near-conflicts: {len(dataset.near_conflicts)}",
            f"test tickets {group_names}: {_group_summary(dataset.test_tickets)} "
            f"(total {len(dataset.test_tickets)})",
            f"dev tickets {group_names}: {_group_summary(dataset.dev_tickets)} "
            f"(total {len(dataset.dev_tickets)})",
        ]
    )


def _table_cell(text: str) -> str:
    return text.replace("|", "\\|")


def _article_cell(article: Article | None, article_id: str) -> str:
    if article is None:
        return f"{article_id} (missing)"
    return f"{article.title} (`{article_id}`, updated {article.updated.isoformat()})"


def _side_table(rows: Sequence[tuple[str, str, str]]) -> list[str]:
    lines = ["| | Side A | Side B |", "|---|---|---|"]
    lines.extend(
        f"| {label} | {_table_cell(left)} | {_table_cell(right)} |" for label, left, right in rows
    )
    return lines


def _ticket_lines(tickets: Sequence[Ticket]) -> list[str]:
    if not tickets:
        return ["- Tickets: none"]
    return ["- Tickets:", *(f"  - `{t.id}` ({t.split.value}): {t.text}" for t in tickets)]


def _review_contradiction(dataset: DataSet, contradiction: Contradiction) -> list[str]:
    articles = dataset.articles_by_id
    side_a, side_b = contradiction.side_a, contradiction.side_b
    tickets = [t for t in dataset.tickets if t.conflict_id == contradiction.id]
    stale = contradiction.likely_stale or "none"
    return [
        f"### {contradiction.id}: {contradiction.kind.value} ({contradiction.split.value})",
        "",
        *_side_table(
            [
                (
                    "Article",
                    _article_cell(articles.get(side_a.article_id), side_a.article_id),
                    _article_cell(articles.get(side_b.article_id), side_b.article_id),
                ),
                ("Quote", side_a.quote, side_b.quote),
                ("Claim", side_a.claim, side_b.claim),
                ("Values", ", ".join(side_a.values), ", ".join(side_b.values)),
            ]
        ),
        "",
        f"- Likely stale: {stale}",
        *_ticket_lines(tickets),
        "- [ ] Reviewed: the two sides cannot both be true for the same customer",
        "",
    ]


def _review_near_conflict(dataset: DataSet, near_conflict: NearConflict) -> list[str]:
    articles = dataset.articles_by_id
    side_a, side_b = near_conflict.side_a, near_conflict.side_b
    pair_ids = {side_a.article_id, side_b.article_id}
    tickets = [
        t
        for t in dataset.tickets
        if t.group is TicketGroup.NEAR_CONFLICT and pair_ids & set(t.expected_articles)
    ]
    return [
        f"### {near_conflict.id}: near-conflict ({near_conflict.split.value})",
        "",
        *_side_table(
            [
                (
                    "Article",
                    _article_cell(articles.get(side_a.article_id), side_a.article_id),
                    _article_cell(articles.get(side_b.article_id), side_b.article_id),
                ),
                ("Quote", side_a.quote, side_b.quote),
            ]
        ),
        "",
        f"- Separating condition: {near_conflict.condition}",
        *_ticket_lines(tickets),
        "- [ ] Reviewed: a careful reader can reconcile the two sides from the text",
        "",
    ]


def build_review_sheet(dataset: DataSet) -> str:
    """Markdown sheet for the human who reads every planted item before the test file is frozen."""
    lines = [
        "# Review sheet",
        "",
        "Generated by `uv run validate-data --review-sheet`. Do not edit by hand.",
        "",
        "## Planted contradictions",
        "",
    ]
    for contradiction in dataset.contradictions:
        lines.extend(_review_contradiction(dataset, contradiction))
    lines.extend(["## Near-conflicts", ""])
    for near_conflict in dataset.near_conflicts:
        lines.extend(_review_near_conflict(dataset, near_conflict))
    return "\n".join(lines)


def _parse_arguments(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="validate-data", description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIRECTORY)
    parser.add_argument(
        "--review-sheet",
        action="store_true",
        help=f"write {REVIEW_SHEET_FILENAME} into the data directory after validating",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    arguments = _parse_arguments(argv)
    data_directory: Path = arguments.data_dir
    dataset, problems = find_problems(data_directory)
    if problems:
        print(f"validate-data: {len(problems)} problem(s)")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    print(build_summary(dataset))
    if arguments.review_sheet:
        sheet_path = data_directory / REVIEW_SHEET_FILENAME
        sheet_path.write_text(build_review_sheet(dataset), encoding="utf-8")
        print(f"wrote {sheet_path}")
    return 0
