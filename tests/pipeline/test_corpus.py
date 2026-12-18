from datetime import date
from pathlib import Path

from pydantic import TypeAdapter

from pipeline.config import load_config
from pipeline.corpus import build_passages, load_corpus, split_into_passages
from pipeline.quotes import normalise_whitespace
from schemas.article import Article, make_passage_id
from schemas.common import Category, Split
from schemas.conflict import Contradiction


def article(body: str) -> Article:
    return Article(
        id="demo-article",
        title="Demo article",
        category=Category.BILLING,
        updated=date(2025, 1, 2),
        body=body,
    )


def test_one_passage_per_heading_with_zero_based_ids() -> None:
    passages = split_into_passages(article("## First\n\nAlpha text.\n\n## Second\n\nBeta text.\n"))
    assert [(p.passage_id, p.heading, p.text) for p in passages] == [
        (make_passage_id("demo-article", 0), "First", "Alpha text."),
        (make_passage_id("demo-article", 1), "Second", "Beta text."),
    ]
    assert passages[0].title == "Demo article"
    assert passages[0].updated == date(2025, 1, 2)


def test_text_before_the_first_heading_joins_the_first_passage() -> None:
    passages = split_into_passages(
        article("Intro line.\n\n## First\n\nAlpha.\n\n## Second\n\nBeta.")
    )
    assert [p.passage_id for p in passages] == ["demo-article#0", "demo-article#1"]
    assert passages[0].text == "Intro line.\n\nAlpha."


def test_deeper_headings_stay_inside_their_section() -> None:
    passages = split_into_passages(article("## First\n\nAlpha.\n\n### Detail\n\nMore.\n"))
    assert len(passages) == 1
    assert "### Detail" in passages[0].text


def test_an_article_without_headings_is_one_passage_headed_by_its_title() -> None:
    [passage] = split_into_passages(article("Just a paragraph."))
    assert (passage.passage_id, passage.heading, passage.text) == (
        "demo-article#0",
        "Demo article",
        "Just a paragraph.",
    )


def test_real_corpus_has_forty_articles_split_by_heading(repository_root: Path) -> None:
    articles = load_corpus(load_config(repository_root / "config.toml").paths.articles)
    assert len(articles) == 40
    passages = build_passages(articles)
    assert len({p.passage_id for p in passages}) == len(passages)
    assert [p.passage_id for p in passages] == sorted(
        (p.passage_id for p in passages),
        key=lambda pid: (pid.split("#")[0], int(pid.split("#")[1])),
    )
    for one_article in articles:
        own = [p for p in passages if p.article_id == one_article.id]
        assert len(own) == one_article.body.count("\n## ") + one_article.body.startswith("## ")


def test_every_dev_contradiction_quote_is_found_in_its_own_article_only(
    repository_root: Path,
) -> None:
    config = load_config(repository_root / "config.toml")
    passages = build_passages(load_corpus(config.paths.articles))
    contradictions = TypeAdapter(list[Contradiction]).validate_json(
        config.paths.conflicts.read_text()
    )
    dev = [c for c in contradictions if c.split is Split.DEV]
    assert len(dev) == 3
    for contradiction in dev:
        for side in (contradiction.side_a, contradiction.side_b):
            wanted = normalise_whitespace(side.quote)
            holders = {p.article_id for p in passages if wanted in normalise_whitespace(p.text)}
            assert holders == {side.article_id}, contradiction.id
