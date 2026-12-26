"""Score every retrieval strategy on the development tickets and apply the selection rule.

The rule was fixed before any candidate was measured: most conflict tickets with both planted
sentences retrieved; then most answerable tickets with an expected article; then the better mean
rank of the first expected-article passage; then the simpler strategy. A strategy replaces the
baseline only if it beats it on the first count without lowering the second.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from harness import ModelCache
from pipeline.config import Config, RetrievalConfig
from pipeline.diagnostics import ANSWERABLE_GROUPS, diagnose_retrieval
from pipeline.embeddings import Embedder
from pipeline.retrieve import Retriever, build_retriever
from pipeline.strategy import BASELINE_NAME, STRATEGIES
from schemas.conflict import Contradiction
from schemas.ticket import Ticket, TicketGroup

SPEC_TOP_K = 6
DEVIATION_TOP_KS = (8, 10)


@dataclass(frozen=True)
class CandidateScore:
    name: str
    top_k: int
    both_articles: int
    both_quotes: int
    conflicts: int
    answerable_hits: int
    answerable: int
    mean_rank: float


def compare_strategies(
    config: Config,
    cache: ModelCache,
    embedder: Embedder,
    tickets: Sequence[Ticket],
    contradictions: Mapping[str, Contradiction],
    *,
    replay: bool,
) -> list[CandidateScore]:
    """Every strategy at six passages, then the baseline at more (a deviation from the spec)."""
    candidates = [(name, SPEC_TOP_K) for name in STRATEGIES]
    candidates += [(BASELINE_NAME, top_k) for top_k in DEVIATION_TOP_KS]
    scores: list[CandidateScore] = []
    for name, top_k in candidates:
        retrieval = RetrievalConfig(top_k=top_k, strategy=name)
        candidate = config.model_copy(update={"retrieval": retrieval})
        retriever = build_retriever(candidate, cache, embedder, replay=replay)
        scores.append(score_strategy(name, retriever, tickets, contradictions))
    return scores


def score_strategy(
    name: str,
    retriever: Retriever,
    tickets: Sequence[Ticket],
    contradictions: Mapping[str, Contradiction],
) -> CandidateScore:
    findings = diagnose_retrieval(tickets, retriever, contradictions)
    conflicts = [f for f in findings if f.ticket.group is TicketGroup.CONFLICT]
    answerable = [f for f in findings if f.ticket.group in ANSWERABLE_GROUPS]
    ranks = [_first_expected_rank(finding.ticket, retriever) for finding in answerable]
    return CandidateScore(
        name=name,
        top_k=retriever.top_k,
        both_articles=sum(1 for finding in conflicts if finding.hit),
        both_quotes=sum(1 for finding in conflicts if finding.quotes_hit),
        conflicts=len(conflicts),
        answerable_hits=sum(1 for finding in answerable if finding.hit),
        answerable=len(answerable),
        mean_rank=sum(ranks) / len(ranks) if ranks else 0.0,
    )


def _first_expected_rank(ticket: Ticket, retriever: Retriever) -> int:
    for rank, passage in enumerate(retriever.rank(ticket.text), start=1):
        if passage.article_id in ticket.expected_articles:
            return rank
    raise ValueError(f"{ticket.id}: no passage of an expected article exists")


def select_strategy(scores: Sequence[CandidateScore]) -> str:
    """The rule in the module docstring, over the six-passage candidates only."""
    eligible = [score for score in scores if score.top_k == SPEC_TOP_K]
    baseline = next(score for score in eligible if score.name == BASELINE_NAME)
    better = [
        score
        for score in eligible
        if score.both_quotes > baseline.both_quotes
        and score.answerable_hits >= baseline.answerable_hits
    ]
    if not better:
        return BASELINE_NAME
    simplicity = list(STRATEGIES)
    best = min(
        better,
        key=lambda score: (
            -score.both_quotes,
            -score.answerable_hits,
            score.mean_rank,
            simplicity.index(score.name),
        ),
    )
    return best.name


def format_comparison(scores: Sequence[CandidateScore]) -> str:
    lines = [
        "retrieval strategies, dev split",
        "",
        "| candidate | top_k | both articles | both quoted sentences "
        "| answerable with expected article | mean rank of first expected passage |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    lines.extend(_format_row(score) for score in scores)
    lines.append("")
    lines.append(f"rows with top_k other than {SPEC_TOP_K} deviate from the spec: information only")
    lines.append(f"selected by the rule: {select_strategy(scores)}")
    return "\n".join(lines)


def _format_row(score: CandidateScore) -> str:
    deviation = " (spec deviation)" if score.top_k != SPEC_TOP_K else ""
    return (
        f"| {score.name}{deviation} | {score.top_k} "
        f"| {score.both_articles}/{score.conflicts} | {score.both_quotes}/{score.conflicts} "
        f"| {score.answerable_hits}/{score.answerable} | {score.mean_rank:.2f} |"
    )
