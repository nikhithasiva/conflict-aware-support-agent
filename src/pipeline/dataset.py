"""Tickets and ground truth, read from the data directory and checked on the way in."""

from pathlib import Path

from pydantic import TypeAdapter

from pipeline.config import Config
from schemas.conflict import Contradiction
from schemas.ticket import Ticket
from schemas.validate_data import load_tickets

CONTRADICTIONS = TypeAdapter(list[Contradiction])


def load_split_tickets(config: Config, split: str) -> list[Ticket]:
    """The tickets of one split ("dev" or "test"), in file order. Raises if any line is invalid."""
    problems: list[str] = []
    tickets = load_tickets(config.paths.tickets(split), problems)
    if problems:
        raise ValueError("invalid tickets: " + "; ".join(problems))
    return tickets


def load_contradictions(path: Path) -> dict[str, Contradiction]:
    """Every entry of conflicts.json, keyed by contradiction id."""
    entries = CONTRADICTIONS.validate_json(path.read_text(encoding="utf-8"))
    return {entry.id: entry for entry in entries}
