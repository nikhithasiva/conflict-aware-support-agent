"""Load the help-centre articles and split them into passages by `##` heading."""

import re
from pathlib import Path

from schemas.article import Article, Passage, make_passage_id
from schemas.validate_data import load_articles

SECTION_HEADING = re.compile(r"^##[ \t]+(?P<heading>\S.*?)[ \t]*$", re.MULTILINE)


def load_corpus(articles_directory: Path) -> list[Article]:
    """Every article in the directory, ordered by file name. Raises if any file is invalid."""
    problems: list[str] = []
    articles = load_articles(articles_directory, problems)
    if problems:
        raise ValueError("invalid articles: " + "; ".join(problems))
    return articles


def split_into_passages(article: Article) -> list[Passage]:
    """One passage per `##` section, in order; `heading_index` is the zero-based section number.

    A passage's text is the section body without its heading line, exactly as written apart
    from leading and trailing whitespace. Text before the first heading is kept by prepending
    it to the first section, so no wording is lost and indices still count headings only. An
    article with no `##` heading becomes one passage headed by the article title.
    """
    matches = list(SECTION_HEADING.finditer(article.body))
    if not matches:
        return [_passage(article, 0, article.title, article.body)]
    preamble = article.body[: matches[0].start()].strip()
    passages: list[Passage] = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(article.body)
        text = article.body[match.end() : end].strip()
        if index == 0 and preamble:
            text = f"{preamble}\n\n{text}".strip()
        passages.append(_passage(article, index, match["heading"], text))
    return passages


def build_passages(articles: list[Article]) -> list[Passage]:
    """All passages of all articles, ordered by article id then heading index."""
    ordered = sorted(articles, key=lambda article: article.id)
    return [passage for article in ordered for passage in split_into_passages(article)]


def _passage(article: Article, heading_index: int, heading: str, text: str) -> Passage:
    return Passage(
        passage_id=make_passage_id(article.id, heading_index),
        article_id=article.id,
        title=article.title,
        updated=article.updated,
        heading=heading,
        text=text,
    )
