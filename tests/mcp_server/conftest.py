"""A fresh copy of the seeded database per test, fake models, and a `HelpDesk` over them."""

import importlib.util
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import closing
from pathlib import Path
from types import ModuleType

import pytest

from mcp_server.service import HelpDesk
from mcp_server.wiring import build_help_desk
from pipeline.config import Config, McpConfig, load_config
from store.clock import Clock
from store.db import connect, fresh_copy
from store.seed import DEFAULT_SEED_PATH, seed_database

FAKES_PATH = Path(__file__).with_name("fake_models.py")
NOW = "2026-06-06T10:00:00Z"


def _load_fakes() -> ModuleType:
    spec = importlib.util.spec_from_file_location("mcp_fake_models", FAKES_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="session")
def fakes() -> ModuleType:
    return _load_fakes()


@pytest.fixture(scope="session")
def seed_path(tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("seed") / "seed.db"
    seed_database(DEFAULT_SEED_PATH, path)
    return path


@pytest.fixture
def database(seed_path: Path, tmp_path: Path) -> Path:
    return fresh_copy(seed_path, tmp_path / "helpdesk.db")


@pytest.fixture
def connection(database: Path) -> Iterator[sqlite3.Connection]:
    with closing(connect(database)) as open_connection:
        yield open_connection


@pytest.fixture
def config(tmp_path: Path) -> Config:
    real = load_config()
    state = McpConfig(chat_backend="anthropic", state=tmp_path / "state")
    return real.model_copy(update={"mcp": state})


@pytest.fixture
def chat(fakes: ModuleType) -> object:
    return fakes.FakeChat()


@pytest.fixture
def make_desk(
    database: Path, config: Config, fakes: ModuleType, chat: object
) -> Callable[..., HelpDesk]:
    def make(now: str = NOW) -> HelpDesk:
        backends = fakes.fake_backends(config, chat)
        return build_help_desk(config, database, Clock.fixed(now), backends)

    return make


@pytest.fixture
def desk(make_desk: Callable[..., HelpDesk]) -> HelpDesk:
    return make_desk()
