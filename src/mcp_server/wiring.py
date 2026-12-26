"""Builds a `HelpDesk` from config.toml, for the server and for in-process callers."""

import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from harness import ModelCache, RunSettings
from mcp_server.audit import Actor
from mcp_server.clock import Clock
from mcp_server.policy_check import PipelinePolicyChecker
from mcp_server.service import HelpDesk
from pipeline.chat import chat_for_backend
from pipeline.config import Config
from pipeline.corpus import load_corpus
from pipeline.embeddings import FastEmbedEmbedder
from pipeline.models_adapter import ChatModel
from pipeline.retrieve import Retriever, build_retriever
from store.models import Role

AGENT_ACTOR = Actor("support-agent", Role.AGENT)


@dataclass(frozen=True)
class Backends:
    """The model-backed parts, and the settings their runs are traced and cached under."""

    retriever: Retriever
    chat: ChatModel
    settings: RunSettings


BackendFactory = Callable[[Config], Backends]


def default_backends(config: Config) -> Backends:
    """Local embeddings and the configured chat backend. Nothing is loaded until first use."""
    cache = ModelCache(config.mcp.state / "cache")
    embedder = FastEmbedEmbedder(config.models.embedding)
    return Backends(
        retriever=build_retriever(config, cache, embedder, replay=False),
        chat=chat_for_backend(config, config.mcp.chat_backend),
        settings=RunSettings(config.mcp.state / "traces", cache, budget=config.run_budget),
    )


def build_help_desk(
    config: Config,
    database: Path | sqlite3.Connection,
    clock: Clock,
    backends: Backends,
    actor: Actor = AGENT_ACTOR,
) -> HelpDesk:
    checker = PipelinePolicyChecker(
        backends.retriever, backends.chat, config.models.chat, backends.settings
    )
    return HelpDesk(
        database,
        clock=clock,
        retriever=backends.retriever,
        articles=load_corpus(config.paths.articles),
        checker=checker,
        actor=actor,
    )
