"""Limits on agent turns, because every real turn costs API money.

The per-minute limit lives in memory. The daily count is also written to a file, so restarting
the server does not reset the cap. Days are counted in UTC on the wall clock, whatever the
ticket clock is pinned to.
"""

import json
import time
from collections import deque
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path
from threading import Lock

from api.errors import ApiFailure

WINDOW_SECONDS = 60.0


def _utc_today() -> date:
    return datetime.now(UTC).date()


class TurnLimits:
    def __init__(
        self,
        per_minute: int,
        daily_cap: int,
        counter_file: Path,
        *,
        monotonic: Callable[[], float] = time.monotonic,
        today: Callable[[], date] = _utc_today,
    ) -> None:
        self.daily_cap = daily_cap
        self._per_minute = per_minute
        self._counter_file = counter_file
        self._monotonic = monotonic
        self._today = today
        self._recent: deque[float] = deque()
        self._lock = Lock()

    def used_today(self) -> int:
        try:
            stored = json.loads(self._counter_file.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return 0
        return int(stored["turns"]) if stored["day"] == self._today().isoformat() else 0

    def take(self) -> None:
        """Count one turn, or raise a 429 and count nothing."""
        with self._lock:
            now = self._monotonic()
            while self._recent and now - self._recent[0] >= WINDOW_SECONDS:
                self._recent.popleft()
            used = self.used_today()
            if used >= self.daily_cap:
                raise ApiFailure(
                    429,
                    "daily_cap_reached",
                    f"The daily limit of {self.daily_cap} agent turns is used up. It resets at "
                    "00:00 UTC.",
                )
            if len(self._recent) >= self._per_minute:
                raise ApiFailure(
                    429,
                    "rate_limited",
                    f"At most {self._per_minute} messages per minute. Wait a moment.",
                )
            self._recent.append(now)
            self._store(used + 1)

    def _store(self, turns: int) -> None:
        self._counter_file.parent.mkdir(parents=True, exist_ok=True)
        content = json.dumps({"day": self._today().isoformat(), "turns": turns})
        self._counter_file.write_text(content, encoding="utf-8")
