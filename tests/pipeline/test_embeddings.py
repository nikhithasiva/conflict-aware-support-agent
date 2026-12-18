import sys
from pathlib import Path

import pytest

from harness import ModelCache, ReplayMissError
from pipeline.embeddings import CachedEmbedder, Embedder, FastEmbedEmbedder


def test_misses_are_embedded_together_and_then_served_from_the_cache(
    tmp_path: Path, embedder: Embedder, embed_calls: list[list[str]]
) -> None:
    cached = CachedEmbedder(embedder, ModelCache(tmp_path), "fake-model")
    first = cached.embed(["alpha beta", "gamma", "alpha beta"])
    assert embed_calls == [["alpha beta", "gamma"]]
    assert first[0] == first[2]
    assert cached.embed(["gamma", "alpha beta"]) == [first[1], first[0]]
    assert len(embed_calls) == 1


def test_only_the_texts_that_miss_reach_the_model(
    tmp_path: Path, embedder: Embedder, embed_calls: list[list[str]]
) -> None:
    cached = CachedEmbedder(embedder, ModelCache(tmp_path), "fake-model")
    cached.embed(["one"])
    cached.embed(["one", "two"])
    assert embed_calls == [["one"], ["two"]]


def test_the_cache_is_keyed_on_the_model_id(
    tmp_path: Path, embedder: Embedder, embed_calls: list[list[str]]
) -> None:
    cache = ModelCache(tmp_path)
    CachedEmbedder(embedder, cache, "model-a").embed(["text"])
    CachedEmbedder(embedder, cache, "model-b").embed(["text"])
    assert len(embed_calls) == 2


def test_replay_serves_cached_texts_without_a_model_and_fails_on_a_miss(
    tmp_path: Path, embedder: Embedder, embed_calls: list[list[str]]
) -> None:
    cache = ModelCache(tmp_path)
    recorded = CachedEmbedder(embedder, cache, "fake-model").embed(["known"])
    embed_calls.clear()
    replaying = CachedEmbedder(embedder, cache, "fake-model", replay=True)
    assert replaying.embed(["known"]) == recorded
    with pytest.raises(ReplayMissError, match="no cached embedding"):
        replaying.embed(["unknown"])
    assert embed_calls == []


def test_fastembed_is_not_imported_until_the_first_embedding_is_needed(
    tmp_path: Path, embedder: Embedder
) -> None:
    sys.modules.pop("fastembed", None)
    lazy = FastEmbedEmbedder("BAAI/bge-small-en-v1.5")
    cache = ModelCache(tmp_path)
    CachedEmbedder(embedder, cache, "BAAI/bge-small-en-v1.5").embed(["cached text"])
    CachedEmbedder(lazy, cache, "BAAI/bge-small-en-v1.5", replay=True).embed(["cached text"])
    assert "fastembed" not in sys.modules
