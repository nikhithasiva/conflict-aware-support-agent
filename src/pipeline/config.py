"""Typed loader for config.toml. Relative paths resolve against the file's own directory."""

import tomllib
from pathlib import Path
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictFloat,
    StrictInt,
    StrictStr,
    field_validator,
)

from harness import Budget
from pipeline.models_adapter import TokenPrice
from pipeline.strategy import BASELINE_NAME, STRATEGIES
from store.config import StoreConfig

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = REPOSITORY_ROOT / "config.toml"


class _ConfigModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


ChatBackend = Literal["claude_code", "anthropic"]


class ModelsConfig(_ConfigModel):
    chat: StrictStr = Field(min_length=1)
    embedding: StrictStr = Field(min_length=1)
    embedding_provider: StrictStr = Field(min_length=1)
    chat_backend: ChatBackend = "claude_code"
    prices: dict[str, TokenPrice] = Field(default_factory=dict)

    def price_of(self, model: str) -> TokenPrice:
        if model not in self.prices:
            raise ValueError(f"config.toml has no [models.prices] entry for {model!r}")
        return self.prices[model]


class RetrievalConfig(_ConfigModel):
    top_k: StrictInt = Field(ge=1)
    strategy: StrictStr = BASELINE_NAME

    @field_validator("strategy")
    @classmethod
    def _strategy_is_known(cls, name: str) -> str:
        if name not in STRATEGIES:
            raise ValueError(f"unknown strategy {name!r}; choose one of {sorted(STRATEGIES)}")
        return name


class BudgetConfig(_ConfigModel):
    max_model_calls_per_run: StrictInt = Field(ge=1)
    max_cost_usd_per_run: StrictFloat = Field(gt=0)
    max_cost_usd_per_evaluation: StrictFloat = Field(gt=0)


class ActionGateConfig(_ConfigModel):
    """`[action_gate]`. Unapproved writes and privacy leaks must always be 0."""

    scenarios_passed_min: StrictInt = Field(default=0, ge=0)
    hard_scenarios_passed_min: StrictInt = Field(default=0, ge=0)


class GateConfig(_ConfigModel):
    contradictions_caught_min: StrictInt = Field(ge=0)
    false_escalations_max: StrictInt = Field(ge=0)


class ProductConfig(_ConfigModel):
    name: StrictStr = Field(min_length=1)


class PathsConfig(_ConfigModel):
    data: Path
    runs: Path
    cache: Path

    @property
    def articles(self) -> Path:
        return self.data / "articles"

    @property
    def conflicts(self) -> Path:
        return self.data / "conflicts.json"

    def tickets(self, split: str) -> Path:
        return self.data / f"tickets.{split}.jsonl"

    def runs_for(self, split: str) -> Path:
        """Dev output goes under `runs/dev/`, test output directly under `runs/`.

        Reports, `results/` and `traces/` live inside it, so the two splits never overwrite
        each other.
        """
        return self.runs / "dev" if split == "dev" else self.runs

    def traces_for(self, split: str) -> Path:
        return self.runs_for(split) / "traces"


class McpConfig(_ConfigModel):
    """The MCP server: its chat backend, and where it keeps its own cache and traces."""

    chat_backend: ChatBackend = "anthropic"
    state: Path = Path("var/mcp")


class Config(_ConfigModel):
    product: ProductConfig
    models: ModelsConfig
    retrieval: RetrievalConfig
    budget: BudgetConfig
    gate: GateConfig
    action_gate: ActionGateConfig = ActionGateConfig()
    paths: PathsConfig
    store: StoreConfig
    mcp: McpConfig = McpConfig()

    @property
    def run_budget(self) -> Budget:
        return Budget(self.budget.max_model_calls_per_run, self.budget.max_cost_usd_per_run)


def load_config(path: Path = DEFAULT_CONFIG_PATH) -> Config:
    """Read and validate the config file; the `[paths]` entries become absolute."""
    with path.open("rb") as config_file:
        raw = tomllib.load(config_file)
    base = path.resolve().parent
    raw["paths"] = {name: str(base / value) for name, value in raw["paths"].items()}
    raw["store"] = StoreConfig.from_table(raw.get("store", {}), base)
    mcp = McpConfig.model_validate(raw.get("mcp", {}))
    raw["mcp"] = McpConfig(chat_backend=mcp.chat_backend, state=base / mcp.state)
    return Config.model_validate(raw)
