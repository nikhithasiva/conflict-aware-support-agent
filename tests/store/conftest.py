import sqlite3
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path

import pytest

from store.db import connect, create_schema
from store.seed import DEFAULT_SEED_PATH, load_fixture, load_seed, seed_database

DATA_DIRECTORY = DEFAULT_SEED_PATH.parents[1]


@pytest.fixture
def empty_database() -> Iterator[sqlite3.Connection]:
    with closing(connect(":memory:")) as connection:
        create_schema(connection)
        yield connection


@pytest.fixture
def seeded(empty_database: sqlite3.Connection) -> sqlite3.Connection:
    load_seed(empty_database, load_fixture(DEFAULT_SEED_PATH))
    return empty_database


@pytest.fixture
def seed_file(tmp_path: Path) -> Path:
    path = tmp_path / "seed.db"
    seed_database(DEFAULT_SEED_PATH, path)
    return path
