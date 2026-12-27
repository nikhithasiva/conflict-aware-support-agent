"""A runner over fake backends. No network."""

import importlib.util
import sys
from collections.abc import Callable
from pathlib import Path
from types import ModuleType

import pytest

from agent.model import AgentModel
from agent.runner import AgentBackends, Runner
from harness import ModelCache
from pipeline.config import Config, load_config
from pipeline.retrieve import build_retriever

TESTS_DIRECTORY = Path(__file__).parent
FAKES_PATH = TESTS_DIRECTORY.parent / "mcp_server" / "fake_models.py"


def _load(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


_load("agent_scripted", TESTS_DIRECTORY / "scripted.py")


@pytest.fixture(scope="session")
def fakes() -> ModuleType:
    return _load("agent_fake_models", FAKES_PATH)


@pytest.fixture
def config() -> Config:
    return load_config()


@pytest.fixture
def make_backends(
    config: Config, fakes: ModuleType, tmp_path: Path
) -> Callable[..., AgentBackends]:
    def make(model: AgentModel, *, replay: bool = False) -> AgentBackends:
        cache = ModelCache(tmp_path / "cache")
        retriever = build_retriever(config, cache, fakes.FakeEmbedder(), replay=replay)
        return AgentBackends(model, fakes.FakeChat(), retriever, cache)

    return make


@pytest.fixture
def make_runner(
    config: Config, make_backends: Callable[..., AgentBackends], tmp_path: Path
) -> Callable[..., Runner]:
    def make(model: AgentModel, *, replay: bool = False) -> Runner:
        backends = make_backends(model, replay=replay)
        return Runner(config, backends, tmp_path / "traces", replay=replay)

    return make
