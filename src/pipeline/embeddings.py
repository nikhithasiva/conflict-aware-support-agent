"""Embedding models behind one small protocol, and a wrapper that serves them from the cache."""

import threading
import time
from collections.abc import Sequence
from typing import TYPE_CHECKING, Protocol

from harness import CacheEntry, ModelCache, ReplayMissError, Usage, cache_key

if TYPE_CHECKING:
    from fastembed import TextEmbedding

CACHE_PARAMS = {"kind": "embedding"}
VECTOR_DECIMALS = 6


class Embedder(Protocol):
    """Turns texts into vectors, one per text, in order."""

    def embed(self, texts: list[str]) -> list[list[float]]: ...


class FastEmbedEmbedder:
    """Local fastembed model. Nothing is imported or downloaded until the first `embed` call."""

    def __init__(self, model_id: str) -> None:
        self._model_id = model_id
        self._lock = threading.Lock()
        self._model: TextEmbedding | None = None

    def embed(self, texts: list[str]) -> list[list[float]]:
        with self._lock:
            if self._model is None:
                self._model = self._load()
            vectors = self._model.embed(texts)
            return [[float(value) for value in vector] for vector in vectors]

    def _load(self) -> "TextEmbedding":
        from fastembed import TextEmbedding

        return TextEmbedding(model_name=self._model_id)


class CachedEmbedder:
    """Embeds through the harness model-call cache, keyed on (model id, text, params).

    A text found in the cache is never embedded again. In replay mode a missing text raises
    `ReplayMissError`, which the harness records as a replay miss, so a replay needs no model.
    Texts that miss are embedded together in one call to the wrapped embedder.
    """

    def __init__(
        self, embedder: Embedder, cache: ModelCache, model_id: str, *, replay: bool = False
    ) -> None:
        self._embedder = embedder
        self._cache = cache
        self._model_id = model_id
        self._replay = replay

    def embed(self, texts: list[str]) -> list[list[float]]:
        keys = [cache_key(self._model_id, text, CACHE_PARAMS) for text in texts]
        entries = [self._cache.get(key) for key in keys]
        missing = sorted({index for index, entry in enumerate(entries) if entry is None})
        if missing:
            self._fill(texts, keys, entries, missing)
        return [_vector(entry) for entry in entries]

    def _fill(
        self,
        texts: Sequence[str],
        keys: Sequence[str],
        entries: list[CacheEntry | None],
        missing: Sequence[int],
    ) -> None:
        if self._replay:
            raise ReplayMissError(
                f"no cached embedding for model {self._model_id!r}, key {keys[missing[0]]}"
            )
        unique_texts = list(dict.fromkeys(texts[index] for index in missing))
        started = time.perf_counter()
        vectors = self._embedder.embed(unique_texts)
        duration_ms = round((time.perf_counter() - started) * 1000 / len(unique_texts), 3)
        by_text = {
            text: CacheEntry(
                response=[round(value, VECTOR_DECIMALS) for value in vector],
                usage=Usage(),
                duration_ms=duration_ms,
            )
            for text, vector in zip(unique_texts, vectors, strict=True)
        }
        for index in missing:
            entry = by_text[texts[index]]
            self._cache.put(keys[index], entry)
            entries[index] = entry


def _vector(entry: CacheEntry | None) -> list[float]:
    if entry is None or not isinstance(entry.response, list):
        raise ValueError("cached embedding is not a list of numbers")
    return [float(value) for value in entry.response if isinstance(value, int | float)]
