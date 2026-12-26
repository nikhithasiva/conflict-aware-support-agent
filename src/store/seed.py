"""Command `seed-db`: builds a database from a seed fixture.

A fixture is a JSON object of row lists, one per table. With `"extends": "base.json"` it starts
from another fixture in the same directory: a row whose id the base already has replaces the
fields it names, and a row with a new id is added.
"""

import argparse
import os
import sqlite3
from collections.abc import Sequence
from contextlib import closing
from pathlib import Path

from pydantic import BaseModel, Field, JsonValue, ValidationError

from schemas.common import ContractModel
from store.config import load_store_config
from store.db import connect, create_schema, transaction
from store.models import (
    Customer,
    Invoice,
    PendingAction,
    PolicyCheck,
    Refund,
    Ticket,
    TicketMessage,
)
from store.rows import insert

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SEED_PATH = REPOSITORY_ROOT / "data" / "seeds" / "base.json"

RawRow = dict[str, JsonValue]
RawTables = dict[str, dict[str, RawRow]]


class SeedError(ValueError):
    """A fixture cannot be read, merged, validated or loaded."""


class FixtureFile(ContractModel):
    """One file as written, before overlaying: rows may be partial."""

    extends: str | None = None
    customers: list[RawRow] = Field(default_factory=list)
    invoices: list[RawRow] = Field(default_factory=list)
    refunds: list[RawRow] = Field(default_factory=list)
    tickets: list[RawRow] = Field(default_factory=list)
    ticket_messages: list[RawRow] = Field(default_factory=list)
    policy_checks: list[RawRow] = Field(default_factory=list)
    pending_actions: list[RawRow] = Field(default_factory=list)


class SeedData(ContractModel):
    """A merged and validated fixture. Fields are in an order that satisfies foreign keys."""

    customers: list[Customer]
    invoices: list[Invoice]
    refunds: list[Refund]
    tickets: list[Ticket]
    ticket_messages: list[TicketMessage]
    policy_checks: list[PolicyCheck]
    pending_actions: list[PendingAction]

    @property
    def tables(self) -> dict[str, Sequence[BaseModel]]:
        return {name: getattr(self, name) for name in type(self).model_fields}

    @property
    def row_counts(self) -> dict[str, int]:
        return {name: len(rows) for name, rows in self.tables.items()}


def _read_file(path: Path) -> FixtureFile:
    try:
        return FixtureFile.model_validate_json(path.read_text(encoding="utf-8"))
    except (OSError, ValidationError) as error:
        raise SeedError(f"{path.name}: {error}") from error


def _row_id(path: Path, table: str, row: RawRow) -> str:
    row_id = row.get("id")
    if not isinstance(row_id, str):
        raise SeedError(f"{path.name}: every row in {table} needs a string id")
    return row_id


def _overlay(tables: RawTables, fixture: FixtureFile, path: Path) -> None:
    for table in SeedData.model_fields:
        rows = tables.setdefault(table, {})
        seen: set[str] = set()
        for row in getattr(fixture, table):
            row_id = _row_id(path, table, row)
            if row_id in seen:
                raise SeedError(f"{path.name}: {table} has id {row_id} twice")
            seen.add(row_id)
            rows[row_id] = {**rows.get(row_id, {}), **row}


def _merge(path: Path, visited: frozenset[Path]) -> RawTables:
    resolved = path.resolve()
    if resolved in visited:
        raise SeedError(f"{path.name}: 'extends' forms a cycle")
    fixture = _read_file(path)
    tables: RawTables = {}
    if fixture.extends is not None:
        tables = _merge(path.parent / fixture.extends, visited | {resolved})
    _overlay(tables, fixture, path)
    return tables


def _stable_order(row: BaseModel) -> tuple[str, str]:
    """By creation time where a row has one, then by id."""
    values = row.model_dump(mode="json")
    return values.get("created_at", ""), values["id"]


def load_fixture(path: Path) -> SeedData:
    """Read a fixture, apply what it extends, and validate every row."""
    tables = _merge(path, frozenset())
    try:
        data = SeedData.model_validate({name: list(rows.values()) for name, rows in tables.items()})
    except ValidationError as error:
        raise SeedError(f"{path.name}: {error}") from error
    for name, rows in data.tables.items():
        setattr(data, name, sorted(rows, key=_stable_order))
    return data


def load_seed(connection: sqlite3.Connection, data: SeedData) -> None:
    """Insert every row in one transaction into a database that already has the schema."""
    try:
        with transaction(connection):
            for rows in data.tables.values():
                for row in rows:
                    insert(connection, row)
    except sqlite3.IntegrityError as error:
        raise SeedError(f"seed rows break a database constraint: {error}") from error


def seed_database(fixture_path: Path, database_path: Path) -> SeedData:
    """Build `database_path` from the fixture; an existing file is replaced only on success."""
    data = load_fixture(fixture_path)
    database_path.parent.mkdir(parents=True, exist_ok=True)
    partial_path = database_path.with_name(f"{database_path.name}.partial")
    partial_path.unlink(missing_ok=True)
    try:
        with closing(connect(partial_path)) as connection:
            create_schema(connection)
            load_seed(connection, data)
        os.replace(partial_path, database_path)
    finally:
        partial_path.unlink(missing_ok=True)
    return data


def _parse_arguments(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="seed-db", description="Build the database from a seed.")
    parser.add_argument("--seed", type=Path, default=DEFAULT_SEED_PATH)
    parser.add_argument("--out", type=Path, help="default: [store] database in config.toml")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    arguments = _parse_arguments(argv)
    database_path: Path = arguments.out or load_store_config().database
    try:
        data = seed_database(arguments.seed, database_path)
    except SeedError as error:
        print(f"seed-db: {error}")
        return 1
    print(f"seed-db: wrote {database_path}")
    for table, count in data.row_counts.items():
        print(f"  {table}: {count}")
    return 0
