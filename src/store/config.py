"""The `[store]` table of config.toml."""

import tomllib
from collections.abc import Mapping
from pathlib import Path

from pydantic import BaseModel, ConfigDict

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = REPOSITORY_ROOT / "config.toml"
DEFAULT_DATABASE = "var/tallybrook.db"


class StoreConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    database: Path = Path(DEFAULT_DATABASE)

    @classmethod
    def from_table(cls, table: Mapping[str, object], base_directory: Path) -> "StoreConfig":
        """Validate the table; a relative database path resolves against `base_directory`."""
        config = cls.model_validate(table)
        return cls(database=base_directory / config.database)


def load_store_config(path: Path = DEFAULT_CONFIG_PATH) -> StoreConfig:
    with path.open("rb") as config_file:
        table = tomllib.load(config_file).get("store", {})
    return StoreConfig.from_table(table, path.resolve().parent)
