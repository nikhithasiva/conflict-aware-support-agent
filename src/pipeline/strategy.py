"""The retrieval strategies that `[retrieval] strategy` in config.toml can name."""

from dataclasses import dataclass

BASELINE_NAME = "baseline"


@dataclass(frozen=True)
class Strategy:
    """How passages are ranked. With every switch off this is dense cosine similarity."""

    query_prefix: bool = False
    article_cap: bool = False
    hybrid: bool = False
    sentence_window: bool = False


# Listed from simplest to least simple: the selection rule breaks its last tie by this order.
STRATEGIES: dict[str, Strategy] = {
    BASELINE_NAME: Strategy(),
    "query_prefix": Strategy(query_prefix=True),
    "article_expand": Strategy(article_cap=True),
    "hybrid": Strategy(hybrid=True),
    "sentence_window": Strategy(sentence_window=True),
    "query_prefix+article_expand": Strategy(query_prefix=True, article_cap=True),
    "query_prefix+hybrid": Strategy(query_prefix=True, hybrid=True),
    "article_expand+hybrid": Strategy(article_cap=True, hybrid=True),
    "query_prefix+article_expand+hybrid": Strategy(
        query_prefix=True, article_cap=True, hybrid=True
    ),
}
