from datetime import date
from pathlib import Path

import pytest
from pydantic import ValidationError

from harness import ModelCache
from pipeline.comparison import CandidateScore, select_strategy
from pipeline.config import RetrievalConfig
from pipeline.embeddings import CachedEmbedder, Embedder
from pipeline.retrieve import QUERY_INSTRUCTION, Retriever
from pipeline.strategy import STRATEGIES
from schemas.article import Passage


def passage(article_id: str, index: int, text: str) -> Passage:
    return Passage(
        passage_id=f"{article_id}#{index}",
        article_id=article_id,
        title="T",
        updated=date(2025, 3, 4),
        heading="H",
        text=text,
    )


def retriever(passages: list[Passage], embedder: Embedder, path: Path, name: str) -> Retriever:
    cached = CachedEmbedder(embedder, ModelCache(path), "fake-model")
    return Retriever(passages, cached, 3, STRATEGIES[name])


def ids(passages: list[Passage]) -> list[str]:
    return [found.passage_id for found in passages]


def test_query_prefix_is_added_to_the_ticket_only(
    tmp_path: Path, embedder: Embedder, embed_calls: list[list[str]]
) -> None:
    passages = [passage("a-one", 0, "alpha")]
    retriever(passages, embedder, tmp_path, "query_prefix").retrieve("my question")
    embedded = [text for batch in embed_calls for text in batch]
    assert sorted(embedded) == sorted([QUERY_INSTRUCTION + "my question", "T: H\nalpha"])


def test_article_expand_allows_at_most_two_passages_per_article(
    tmp_path: Path, embedder: Embedder
) -> None:
    passages = [passage("a-one", index, "refund window") for index in range(3)]
    passages.append(passage("b-two", 0, "unrelated words"))
    found = retriever(passages, embedder, tmp_path, "article_expand")
    assert ids(found.retrieve("refund window")) == ["a-one#0", "a-one#1", "b-two#0"]
    assert ids(found.rank("refund window"))[-1] == "a-one#2"


def test_sentence_window_scores_a_passage_by_its_best_sentence(
    tmp_path: Path, embedder: Embedder
) -> None:
    diluted = "Refund window. " + "Many other unrelated filler words follow here. " * 6
    passages = [passage("a-one", 0, "Refund paperwork guide."), passage("b-two", 0, diluted)]
    found = retriever(passages, embedder, tmp_path, "sentence_window")
    assert ids(found.retrieve("refund window"))[0] == "b-two#0"


def test_an_unknown_strategy_is_rejected_by_the_config() -> None:
    with pytest.raises(ValidationError, match="unknown strategy"):
        RetrievalConfig(top_k=6, strategy="magic")


def score(name: str, quotes: int, answerable: int = 5, rank: float = 2.0) -> CandidateScore:
    return CandidateScore(name, 6, quotes, quotes, 3, answerable, 7, rank)


def test_a_candidate_must_beat_the_baseline_without_losing_answerable_tickets() -> None:
    scores = [score("baseline", 1), score("hybrid", 2, answerable=4), score("query_prefix", 1, 7)]
    assert select_strategy(scores) == "baseline"


def test_ties_are_broken_by_answerable_then_rank_then_simplicity() -> None:
    base = score("baseline", 1)
    assert select_strategy([base, score("query_prefix", 2), score("hybrid", 2, 6)]) == "hybrid"
    assert select_strategy([base, score("query_prefix", 2), score("hybrid", 2, rank=1.0)]) == (
        "hybrid"
    )
    assert select_strategy([base, score("hybrid", 2), score("query_prefix", 2)]) == "query_prefix"
