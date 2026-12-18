"""Retrieval: cosine similarity between the ticket and every passage, held in memory."""

import threading
from collections.abc import Sequence

import numpy as np
from numpy.typing import NDArray

from harness import ModelCache, Step, StepContext
from pipeline.config import Config
from pipeline.corpus import build_passages, load_corpus
from pipeline.embeddings import CachedEmbedder, Embedder
from pipeline.inputs import TicketInput
from schemas.article import Passage

RETRIEVE_STEP = "retrieve"

Matrix = NDArray[np.float64]


def passage_embedding_text(passage: Passage) -> str:
    """What gets embedded for a passage: its article title and heading give the body context."""
    return f"{passage.title}: {passage.heading}\n{passage.text}"


class Retriever:
    """Finds the passages closest to a text.

    Passage embeddings are computed once, on first use, and shared by every thread. Ties in
    similarity are broken by passage order, which is by article id then heading index.
    """

    def __init__(self, passages: Sequence[Passage], embedder: CachedEmbedder, top_k: int) -> None:
        self._passages = list(passages)
        self._embedder = embedder
        self.top_k = top_k
        self._lock = threading.Lock()
        self._index: Matrix | None = None

    def retrieve(self, text: str) -> list[Passage]:
        index = self._passage_index()
        [vector] = self._embedder.embed([text])
        scores = index @ _unit_rows(np.array([vector], dtype=np.float64))[0]
        order = np.argsort(-scores, kind="stable")[: self.top_k]
        return [self._passages[position] for position in order]

    def _passage_index(self) -> Matrix:
        with self._lock:
            if self._index is None:
                texts = [passage_embedding_text(passage) for passage in self._passages]
                vectors = self._embedder.embed(texts)
                self._index = _unit_rows(np.array(vectors, dtype=np.float64))
            return self._index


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
    return Retriever(passages, cached, config.retrieval.top_k)
