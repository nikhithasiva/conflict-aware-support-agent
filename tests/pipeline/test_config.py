from pathlib import Path

import pytest
from pydantic import ValidationError

from pipeline.config import load_config


def test_real_config_loads_with_absolute_paths(repository_root: Path) -> None:
    config = load_config(repository_root / "config.toml")
    assert config.product.name == "Tallybrook"
    assert config.models.embedding == "BAAI/bge-small-en-v1.5"
    assert config.retrieval.top_k == 6
    assert config.gate.contradictions_caught_min == 8
    assert config.run_budget.max_model_calls == 6
    assert config.paths.data == repository_root / "data"
    assert config.paths.cache == repository_root / "cache"


def test_relative_paths_resolve_against_the_config_file_not_the_cwd(
    help_centre: Path, monkeypatch: pytest.MonkeyPatch, tmp_path_factory: pytest.TempPathFactory
) -> None:
    monkeypatch.chdir(tmp_path_factory.mktemp("elsewhere"))
    config = load_config(help_centre / "config.toml")
    assert config.paths.data == help_centre / "data"
    assert config.paths.articles == help_centre / "data" / "articles"
    assert config.paths.tickets("dev") == help_centre / "data" / "tickets.dev.jsonl"


def test_dev_and_test_runs_use_separate_directories(help_centre: Path) -> None:
    paths = load_config(help_centre / "config.toml").paths
    assert paths.runs_for("test") == help_centre / "runs"
    assert paths.runs_for("dev") == help_centre / "runs" / "dev"
    assert paths.traces_for("test") == help_centre / "runs" / "traces"
    assert paths.traces_for("dev") == help_centre / "runs" / "dev" / "traces"


def test_unknown_keys_are_rejected(help_centre: Path) -> None:
    path = help_centre / "bad.toml"
    path.write_text((help_centre / "config.toml").read_text() + "\n[extra]\nx = 1\n")
    with pytest.raises(ValidationError):
        load_config(path)
