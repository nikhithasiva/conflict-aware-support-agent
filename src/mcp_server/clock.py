"""Where "now" comes from. Scenarios pass `store.clock.Clock`; the live server may use this one."""

from datetime import UTC, datetime
from typing import Protocol


class Clock(Protocol):
    def now(self) -> datetime:
        """Aware UTC, in whole seconds."""
        ...


class SystemClock:
    """The wall clock, for interactive use only."""

    def now(self) -> datetime:
        return datetime.now(UTC).replace(microsecond=0)
