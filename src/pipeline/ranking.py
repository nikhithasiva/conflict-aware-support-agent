"""Pure ranking helpers. A ranking is a list of item positions, best first."""

import math
import re
from collections import Counter
from collections.abc import Sequence

BM25_K1 = 1.2
BM25_B = 0.75
RRF_K = 60

_TOKEN = re.compile(r"[a-z0-9]+")
_BLOCK_BREAK = re.compile(r"\n\s*\n|\n(?=\s*(?:[-*|]|\d+\.)\s)")
_SENTENCE_BREAK = re.compile(r"(?<=[.!?])\s+")


def tokenize(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


def split_sentences(text: str) -> list[str]:
    """Sentences, list items and table rows, each with its whitespace normalised."""
    blocks = (" ".join(block.split()) for block in _BLOCK_BREAK.split(text))
    return [sentence for block in blocks for sentence in _SENTENCE_BREAK.split(block) if sentence]


class Bm25:
    """Okapi BM25 over a fixed set of documents."""

    def __init__(self, documents: Sequence[str]) -> None:
        self._term_counts = [Counter(tokenize(document)) for document in documents]
        self._lengths = [sum(counts.values()) for counts in self._term_counts]
        self._average_length = sum(self._lengths) / max(len(self._lengths), 1) or 1.0
        self._document_counts = Counter(term for counts in self._term_counts for term in counts)

    def ranking(self, query: str) -> list[int]:
        """Documents sharing a term with the query, best first; ties keep document order."""
        terms = tokenize(query)
        scores = [self._score(terms, position) for position in range(len(self._term_counts))]
        matching = [position for position, score in enumerate(scores) if score > 0]
        return sorted(matching, key=lambda position: -scores[position])

    def _score(self, terms: Sequence[str], position: int) -> float:
        counts = self._term_counts[position]
        relative_length = self._lengths[position] / self._average_length
        saturation = BM25_K1 * (1 - BM25_B + BM25_B * relative_length)
        return sum(
            self._idf(term) * counts[term] * (BM25_K1 + 1) / (counts[term] + saturation)
            for term in terms
            if term in counts
        )

    def _idf(self, term: str) -> float:
        with_term = self._document_counts[term]
        return math.log(1 + (len(self._term_counts) - with_term + 0.5) / (with_term + 0.5))


def reciprocal_rank_fusion(rankings: Sequence[Sequence[int]], count: int) -> list[int]:
    """All `count` items, ordered by the sum of 1 / (k + rank) over the rankings listing them."""
    scores = [0.0] * count
    for ranking in rankings:
        for rank, position in enumerate(ranking, start=1):
            scores[position] += 1 / (RRF_K + rank)
    return sorted(range(count), key=lambda position: -scores[position])


def cap_per_group(ranking: Sequence[int], groups: Sequence[str], limit: int) -> list[int]:
    """Move every item beyond the first `limit` of its group behind all the others."""
    taken: Counter[str] = Counter()
    kept: list[int] = []
    overflow: list[int] = []
    for position in ranking:
        taken[groups[position]] += 1
        (kept if taken[groups[position]] <= limit else overflow).append(position)
    return kept + overflow
