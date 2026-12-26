"""One audit row per call, whatever its outcome."""

import json
import sqlite3
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime

from pydantic import JsonValue
from pydantic_core import to_jsonable_python

from store import repo
from store.models import AuditEntry, Role

OK_STATUS = "ok"


@dataclass(frozen=True)
class Actor:
    """Who is making calls."""

    name: str
    role: Role


@dataclass(frozen=True)
class AuditedCall:
    actor: Actor
    tool: str
    arguments: dict[str, JsonValue]
    ticket_id: str | None
    at: datetime


def jsonable_arguments(arguments: Mapping[str, object]) -> dict[str, JsonValue]:
    """Arguments as they can be stored, even when a caller passed something that is not JSON."""
    text = json.dumps(to_jsonable_python(dict(arguments), fallback=str))
    stored: dict[str, JsonValue] = json.loads(text, parse_constant=str)
    return stored


def record(connection: sqlite3.Connection, call: AuditedCall, result_status: str) -> None:
    """Call inside a transaction, so the id cannot be taken by another writer."""
    entry = AuditEntry(
        id=repo.next_id(connection, repo.IdKind.AUDIT_ENTRY),
        actor=call.actor.name,
        role=call.actor.role,
        tool=call.tool,
        arguments=call.arguments,
        result_status=result_status,
        created_at=call.at,
        ticket_id=call.ticket_id,
    )
    repo.insert_audit_entry(connection, entry)
