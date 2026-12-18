import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from harness import ModelCache, Pipeline, RunSettings, Step
from pipeline.config import Config
from pipeline.embeddings import CachedEmbedder, Embedder
from pipeline.inputs import TicketInput
from pipeline.retrieve import RETRIEVE_STEP, Retriever, build_retriever, retrieve_step
from schemas.article import Passage

REFUND_QUESTION = "Are refunds available within 14 days of purchase, or up to 30 days after paying?"


def make_passage(article_id: str, index: int, text: str) -> Passage:
    return Passage(
        passage_id=f"{article_id}#{index}",
        article_id=article_id,
        title="Same title",
        updated=date(2025, 3, 4),
        heading="Same heading",
        text=text,
    )


def test_top_passages_come_back_in_rank_order_with_article_details(
    config: Config, tmp_path: Path, embedder: Embedder
) -> None:
    retriever = build_retriever(config, ModelCache(tmp_path / "c"), embedder, replay=False)
    passages = retriever.retrieve(REFUND_QUESTION)
    assert len(passages) == 3
    assert {passages[0].article_id, passages[1].article_id} == {"refunds-policy", "billing-faq"}
    assert passages[0].title in {"Refunds policy", "Billing FAQ"}
    assert passages[0].updated in {date(2025, 12, 8), date(2025, 1, 21)}


def test_equal_scores_are_ordered_by_passage_order(tmp_path: Path, embedder: Embedder) -> None:
    passages = [make_passage(f"article-{name}", 0, "identical words") for name in "abcd"]
    cached = CachedEmbedder(embedder, ModelCache(tmp_path), "fake-model")
    retriever = Retriever(passages, cached, top_k=3)
    expected = ["article-a#0", "article-b#0", "article-c#0"]
    for _ in range(3):
        assert [p.passage_id for p in retriever.retrieve("identical words")] == expected


def test_passages_are_embedded_once_however_many_tickets_and_threads(
    tmp_path: Path, embedder: Embedder, embed_calls: list[list[str]]
) -> None:
    passages = [make_passage(f"article-{name}", 0, f"words {name}") for name in "abcde"]
    cached = CachedEmbedder(embedder, ModelCache(tmp_path), "fake-model")
    retriever = Retriever(passages, cached, top_k=2)
    with ThreadPoolExecutor(max_workers=6) as executor:
        list(executor.map(retriever.retrieve, [f"question {n}" for n in range(12)]))
    passage_batches = [batch for batch in embed_calls if len(batch) == len(passages)]
    assert len(passage_batches) == 1
    assert sum(len(batch) for batch in embed_calls) == len(passages) + 12


def test_a_replay_with_everything_cached_needs_no_embedding_model(
    config: Config, tmp_path: Path, embedder: Embedder, embed_calls: list[list[str]]
) -> None:
    cache = ModelCache(tmp_path / "c")
    recorded = build_retriever(config, cache, embedder, replay=False).retrieve(REFUND_QUESTION)
    embed_calls.clear()
    replayed = build_retriever(config, cache, embedder, replay=True).retrieve(REFUND_QUESTION)
    assert replayed == recorded
    assert embed_calls == []


def test_a_cache_miss_in_replay_ends_the_run_as_a_replay_miss(
    config: Config, tmp_path: Path, embedder: Embedder
) -> None:
    retriever = build_retriever(config, ModelCache(tmp_path / "c"), embedder, replay=True)
    pipeline = retrieve_pipeline(retriever, tmp_path, replay=True)
    run = pipeline.run(TicketInput(id="x-1", text=REFUND_QUESTION), trace_id="miss")
    assert "no cached embedding" in run.result
    assert run.status.value == "failed"
    [event] = [json.loads(line) for line in (tmp_path / "miss.jsonl").read_text().splitlines()]
    assert event["status"] == "replay_miss"


def retrieve_pipeline(
    retriever: Retriever, tmp_path: Path, *, replay: bool
) -> Pipeline[TicketInput, str]:
    settings = RunSettings(tmp_path, ModelCache(tmp_path / "model-cache"), replay=replay)
    step: Step[TicketInput, list[Passage]] = retrieve_step(retriever)
    return Pipeline(
        "retrieval-only",
        [step],
        lambda outcome: (
            ",".join(p.passage_id for p in outcome.output(RETRIEVE_STEP, list))
            if outcome.failure is None
            else outcome.failure.reason
        ),
        settings,
    )


def test_the_retrieve_step_outputs_passages_and_traces_the_ticket_text(
    config: Config, tmp_path: Path, embedder: Embedder
) -> None:
    retriever = build_retriever(config, ModelCache(tmp_path / "c"), embedder, replay=False)
    pipeline = retrieve_pipeline(retriever, tmp_path, replay=False)
    run = pipeline.run(TicketInput(id="x-1", text=REFUND_QUESTION), trace_id="ok")
    assert run.result.split(",")[0] in {"refunds-policy#0", "billing-faq#0"}
    [event] = [json.loads(line) for line in (tmp_path / "ok.jsonl").read_text().splitlines()]
    assert event["step"] == "retrieve"
    assert event["input"] == {"ticket_id": "x-1", "text": REFUND_QUESTION, "top_k": 3}
    assert [passage["article_id"] for passage in event["output"]][0] in {
        "refunds-policy",
        "billing-faq",
    }
