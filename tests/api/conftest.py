"""The app over a temporary database, a scripted agent model and fake policy-check models."""

import importlib.util
import sys
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from pathlib import Path
from types import ModuleType

import pytest
from fastapi.testclient import TestClient

from agent.model import AgentModel
from api.app import ApiSettings, create_app
from api.live import LiveBackends
from pipeline.config import Config, McpConfig, load_config

TESTS_DIRECTORY = Path(__file__).parents[1]


def _load(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


scripted_module = _load("api_scripted", TESTS_DIRECTORY / "agent" / "scripted.py")


@pytest.fixture(scope="session")
def scripted() -> ModuleType:
    return scripted_module


@pytest.fixture(scope="session")
def fakes() -> ModuleType:
    return _load("api_fake_models", TESTS_DIRECTORY / "mcp_server" / "fake_models.py")


@pytest.fixture
def config(tmp_path: Path) -> Config:
    state = McpConfig(chat_backend="anthropic", state=tmp_path / "state")
    return load_config().model_copy(update={"mcp": state})


MakeClient = Callable[..., AbstractContextManager[TestClient]]


@pytest.fixture
def make_client(config: Config, fakes: ModuleType, tmp_path: Path) -> MakeClient:
    @contextmanager
    def make(model: AgentModel, **overrides: object) -> Iterator[TestClient]:
        options: dict[str, object] = {"now": "2026-03-20T10:00:00Z", **overrides}
        settings = ApiSettings(config, tmp_path / "live.db", **options)  # type: ignore[arg-type]
        app = create_app(settings, lambda used: LiveBackends(model, fakes.fake_backends(used)))
        with TestClient(app, base_url="http://127.0.0.1") as client:
            yield client

    return make
