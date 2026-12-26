"""Time for the data layer: a fixed "now" and the one timestamp format.

Nothing in this package reads the wall clock. A scenario chooses its own "now", so date
arithmetic gives the same result on any day.
"""

import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated

from pydantic import BeforeValidator, PlainSerializer

TIMESTAMP_PATTERN = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")


def require_utc(moment: datetime) -> datetime:
    """Return `moment` if it is timezone-aware, UTC and in whole seconds."""
    if moment.utcoffset() != timedelta(0):
        raise ValueError(f"timestamp must be timezone-aware UTC, got {moment.isoformat()}")
    if moment.microsecond:
        raise ValueError("timestamp must be in whole seconds")
    return moment.astimezone(UTC)


def parse_timestamp(value: object) -> datetime:
    """Accept an aware UTC datetime or a string such as `2026-03-31T10:00:00Z`."""
    if isinstance(value, datetime):
        return require_utc(value)
    if isinstance(value, str) and TIMESTAMP_PATTERN.fullmatch(value):
        return require_utc(datetime.fromisoformat(value))
    raise ValueError(f"expected a UTC timestamp like 2026-03-31T10:00:00Z, got {value!r}")


def format_timestamp(moment: datetime) -> str:
    """The stored form. Fixed width, so sorting the text sorts by time."""
    return require_utc(moment).replace(tzinfo=None).isoformat() + "Z"


UtcTimestamp = Annotated[
    datetime,
    BeforeValidator(parse_timestamp),
    PlainSerializer(format_timestamp, when_used="json"),
]


@dataclass(frozen=True)
class Clock:
    """A clock stopped at the instant the caller supplies."""

    instant: datetime

    def __post_init__(self) -> None:
        require_utc(self.instant)

    @classmethod
    def fixed(cls, timestamp: str) -> "Clock":
        return cls(parse_timestamp(timestamp))

    def now(self) -> datetime:
        return self.instant
