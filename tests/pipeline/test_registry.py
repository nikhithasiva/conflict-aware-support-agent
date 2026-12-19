import json
from collections.abc import Mapping
from pathlib import Path

from harness import ModelCache, RunSettings
from pipeline.config import Config
from pipeline.embeddings import Embedder
from pipeline.registry import PIPELINE_BUILDERS, PipelineBuilder, build_factories, trace_id_for
from pipeline.retrieve import build_retriever
from schemas.result import PipelineResult


def test_the_real_registry_holds_the_plain_bot_and_the_agent() -> None:
    assert sorted(PIPELINE_BUILDERS) == ["agent", "plain"]


def test_trace_ids_are_deterministic() -> None:
    assert trace_id_for("agent", 2, "t-017") == "agent-r2-t-017"


def test_factories_adapt_a_harness_pipeline_to_the_evalkit_protocol(
    config: Config,
    tmp_path: Path,
    embedder: Embedder,
    fake_registry: Mapping[str, PipelineBuilder],
) -> None:
    cache = ModelCache(config.paths.cache)
    settings = RunSettings(tmp_path / "traces", cache)
    retriever = build_retriever(config, cache, embedder, replay=False)
    factories = build_factories(fake_registry, config, settings, retriever)
    assert list(factories) == ["agent"]

    result, trace_id = factories["agent"](2).run({"id": "t-1", "text": "refund days question"})

    assert trace_id == "agent-r2-t-1"
    assert isinstance(result, PipelineResult)
    assert result.trace_id == trace_id
    assert result.ticket_id == "t-1"
    steps = [
        json.loads(line)["step"]
        for line in (tmp_path / "traces" / f"{trace_id}.jsonl").read_text().splitlines()
    ]
    assert steps == ["retrieve", "check"]
