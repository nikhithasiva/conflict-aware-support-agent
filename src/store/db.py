"""Connections, the schema, transactions and fresh copies.

Connections run in sqlite3's autocommit mode: a statement outside `transaction` commits at once.
This also lets `PRAGMA foreign_keys` take effect, which it does not inside an open transaction.
"""

import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

SCHEMA_PATH = Path(__file__).with_name("schema.sql")
IN_MEMORY = ":memory:"


def connect(path: Path | str) -> sqlite3.Connection:
    """Open a database with rows addressable by column name and foreign keys enforced."""
    connection = sqlite3.connect(path, autocommit=True)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def create_schema(connection: sqlite3.Connection) -> None:
    """Create every table and index in an empty database."""
    connection.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))


@contextmanager
def transaction(connection: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """Commit on success, roll back on any exception. May be nested."""
    if connection.in_transaction:
        with _savepoint(connection):
            yield connection
        return
    connection.execute("BEGIN IMMEDIATE")
    try:
        yield connection
        connection.execute("COMMIT")
    finally:
        if connection.in_transaction:
            connection.execute("ROLLBACK")


@contextmanager
def _savepoint(connection: sqlite3.Connection) -> Iterator[None]:
    connection.execute("SAVEPOINT nested")
    try:
        yield
    except BaseException:
        connection.execute("ROLLBACK TO nested")
        raise
    finally:
        connection.execute("RELEASE nested")


def _copy_into(source_path: Path, destination: sqlite3.Connection) -> None:
    source_uri = f"{source_path.resolve().as_uri()}?mode=ro"
    with closing(sqlite3.connect(source_uri, uri=True)) as source:
        source.backup(destination)


def fresh_copy(source_path: Path, destination_path: Path) -> Path:
    """Overwrite `destination_path` with a copy of the database at `source_path`."""
    if source_path.resolve() == destination_path.resolve():
        raise ValueError("a fresh copy needs a destination other than its source")
    destination_path.parent.mkdir(parents=True, exist_ok=True)
    with closing(connect(destination_path)) as destination:
        _copy_into(source_path, destination)
    return destination_path


def fresh_memory_copy(source_path: Path) -> sqlite3.Connection:
    """An in-memory copy of the database at `source_path`. The caller closes it."""
    destination = connect(IN_MEMORY)
    _copy_into(source_path, destination)
    return destination
