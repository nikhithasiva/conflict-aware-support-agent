"""Help-centre articles and the passages they are split into."""

import re
from datetime import date
from typing import Self

from pydantic import model_validator

from schemas.common import ArticleId, Category, ContractModel, NonEmptyStr

PASSAGE_ID_PATTERN = re.compile(r"^(?P<article_id>[a-z0-9]+(?:-[a-z0-9]+)*)#(?P<index>\d+)$")


class ArticleMeta(ContractModel):
    """Front matter of an article file."""

    id: ArticleId
    title: NonEmptyStr
    category: Category
    updated: date


class Article(ArticleMeta):
    """A whole article: front matter plus the markdown body that follows it."""

    body: NonEmptyStr


class Passage(ContractModel):
    """One heading's section of an article.

    `passage_id` is `"{article_id}#{heading_index}"`, where heading_index is the zero-based
    position of the section in the article.
    """

    passage_id: NonEmptyStr
    article_id: ArticleId
    title: NonEmptyStr
    updated: date
    heading: NonEmptyStr
    text: NonEmptyStr

    @model_validator(mode="after")
    def _passage_id_matches_article(self) -> Self:
        match = PASSAGE_ID_PATTERN.match(self.passage_id)
        if match is None or match["article_id"] != self.article_id:
            raise ValueError(
                f"passage_id {self.passage_id!r} must be '{self.article_id}#<heading_index>'"
            )
        return self


def make_passage_id(article_id: str, heading_index: int) -> str:
    """Build a passage id from an article id and a zero-based heading index."""
    return f"{article_id}#{heading_index}"
