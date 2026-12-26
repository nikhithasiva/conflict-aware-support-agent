"""What one tool call may use."""

import sqlite3
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime

from mcp_server.policy_check import PolicyChecker
from pipeline.retrieve import Retriever
from schemas.article import Article


@dataclass(frozen=True)
class CallContext:
    connection: sqlite3.Connection
    now: datetime
    retriever: Retriever
    articles: Mapping[str, Article]
    checker: PolicyChecker


type Commit[Data] = Callable[[], Data]
"""The part of a call that runs inside the database transaction."""
