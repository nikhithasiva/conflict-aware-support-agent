"""Retrieval: rank every passage against the ticket, held in memory.

The default is cosine similarity; `pipeline.strategy` names the alternatives.
"""

import threading
from collections.abc import Sequence

import numpy as np
from numpy.typing import NDArray

from harness import ModelCache, Step, StepContext
from pipeline.config import Config
from pipeline.corpus import build_passages, load_corpus
from pipeline.embeddings import CachedEmbedder, Embedder
from pipeline.inputs import TicketInput
from pipeline.ranking import Bm25, cap_per_group, reciprocal_rank_fusion, split_sentences
from pipeline.strategy import STRATEGIES, Strategy
from schemas.article import Passage

RETRIEVE_STEP = "retrieve"
QUERY_INSTRUCTION = "Represent this sentence for searching relevant passages: "
MAX_PASSAGES_PER_ARTICLE = 2

Matrix = NDArray[np.float64]
Owners = NDArray[np.intp]


def passage_embedding_text(passage: Passage) -> str:
    """What gets embedded for a passage: its article title and heading give the body context."""
    return f"{passage.title}: {passage.heading}\n{passage.text}"


class Retriever:
    """Finds the passages closest to a text.

    Embeddings are computed once, on first use, and shared by every thread. Ties are broken by
    passage order, which is by article id then heading index.
    """

    def __init__(
        self,
        passages: Sequence[Passage],
        embedder: CachedEmbedder,
        top_k: int,
        strategy: Strategy | None = None,
    ) -> None:
        self._passages = list(passages)
        self._embedder = embedder
        self.top_k = top_k
        self._strategy = strategy or Strategy()
        self._bm25 = Bm25([passage_embedding_text(passage) for passage in self._passages])
        self._lock = threading.Lock()
        self._index: tuple[Matrix, Owners] | None = None

    def retrieve(self, text: str) -> list[Passage]:
        return self.rank(text)[: self.top_k]

    def rank(self, text: str) -> list[Passage]:
        """Every passage, best first."""
        order = self._dense_ranking(text)
        if self._strategy.hybrid:
            rankings = [order, self._bm25.ranking(text)]
            order = reciprocal_rank_fusion(rankings, len(self._passages))
        if self._strategy.article_cap:
            articles = [passage.article_id for passage in self._passages]
            order = cap_per_group(order, articles, MAX_PASSAGES_PER_ARTICLE)
        return [self._passages[position] for position in order]

    def _dense_ranking(self, text: str) -> list[int]:
        """A passage scores as its best embedded unit: itself, or one of its sentences."""
        matrix, owners = self._unit_index()
        query = QUERY_INSTRUCTION + text if self._strategy.query_prefix else text
        [vector] = self._embedder.embed([query])
        unit_scores = matrix @ _unit_rows(np.array([vector], dtype=np.float64))[0]
        scores = np.full(len(self._passages), -np.inf)
        np.maximum.at(scores, owners, unit_scores)
        return [int(position) for position in np.argsort(-scores, kind="stable")]

    def _unit_index(self) -> tuple[Matrix, Owners]:
        with self._lock:
            if self._index is None:
                units = [
                    (position, unit)
                    for position, passage in enumerate(self._passages)
                    for unit in self._embedding_units(passage)
                ]
                vectors = self._embedder.embed([unit for _, unit in units])
                matrix = _unit_rows(np.array(vectors, dtype=np.float64))
                owners = np.array([position for position, _ in units], dtype=np.intp)
                self._index = matrix, owners
            return self._index

    def _embedding_units(self, passage: Passage) -> list[str]:
        whole = [passage_embedding_text(passage)]
        if not self._strategy.sentence_window:
            return whole
        return split_sentences(passage.text) or whole


def _unit_rows(matrix: Matrix) -> Matrix:
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    return matrix / np.where(norms == 0, 1.0, norms)


def retrieve_step(retriever: Retriever) -> Step[TicketInput, list[Passage]]:
    """The shared retrieve step: its output is the top-k passages in rank order."""

    def run(context: StepContext[TicketInput]) -> list[Passage]:
        return retriever.retrieve(context.input.text)

    def describe_input(context: StepContext[TicketInput]) -> object:
        return {
            "ticket_id": context.input.id,
            "text": context.input.text,
            "top_k": retriever.top_k,
        }

    return Step(RETRIEVE_STEP, run, describe_input=describe_input)


def build_retriever(
    config: Config, cache: ModelCache, embedder: Embedder, *, replay: bool
) -> Retriever:
    """A retriever over the configured articles. Cheap to build: nothing is embedded until the
    first `retrieve`, and nothing reaches `embedder` when every embedding is already cached."""
    passages = build_passages(load_corpus(config.paths.articles))
    cached = CachedEmbedder(embedder, cache, config.models.embedding, replay=replay)
    strategy = STRATEGIES[config.retrieval.strategy]
    return Retriever(passages, cached, config.retrieval.top_k, strategy)
