import tomllib
from pathlib import Path


def test_config_has_required_sections(repository_root: Path) -> None:
    config = tomllib.loads((repository_root / "config.toml").read_text())
    assert config["product"]["name"] == "Tallybrook"
    assert config["models"]["embedding"] == "BAAI/bge-small-en-v1.5"
    assert config["retrieval"]["top_k"] == 6
    assert config["gate"] == {"contradictions_caught_min": 8, "false_escalations_max": 3}
    assert {"max_model_calls_per_run", "max_cost_usd_per_run"} <= set(config["budget"])
    assert set(config["paths"]) == {"data", "runs", "cache"}
