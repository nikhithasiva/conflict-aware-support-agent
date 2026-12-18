"""The object step code uses for every model call: caching, replay, budgets and usage totals."""

import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass

from pydantic import JsonValue

from harness.cache import CacheEntry, ModelCache, Usage, cache_key

ModelCall = Callable[[], tuple[JsonValue, Usage]]


class BudgetExceededError(Exception):
    """A run went over its model-call or cost cap."""


class ReplayMissError(Exception):
    """Replay mode was asked for a model call that is not in the cache."""


@dataclass(frozen=True)
class Budget:
    """Per-run caps. `None` means no cap."""

    max_model_calls: int | None = None
    max_cost_usd: float | None = None


class RunLedger:
    """Model calls and cost spent so far in one run, checked against the budget."""

    def __init__(self, budget: Budget) -> None:
        self._budget = budget
        self._lock = threading.Lock()
        self._calls = 0
        self._cost_usd = 0.0

    def reserve_call(self) -> None:
        with self._lock:
            limit = self._budget.max_model_calls
            if limit is not None and self._calls >= limit:
                raise BudgetExceededError(f"model call cap of {limit} reached")
            self._calls += 1

    def add_cost(self, cost_usd: float) -> None:
        with self._lock:
            self._cost_usd += cost_usd
            limit = self._budget.max_cost_usd
            if limit is not None and self._cost_usd > limit:
                raise BudgetExceededError(
                    f"cost ${self._cost_usd:.6f} exceeds the cap of ${limit:.6f}"
                )


@dataclass(frozen=True)
class AttemptUsage:
    """Totals over the model calls made in one step attempt."""

    input_tokens: int
    output_tokens: int
    cost_usd: float
    all_cache_hits: bool
    recorded_duration_ms: float
    elapsed_ms: float


class ModelCaller:
    """Handed to a step attempt as `context.model`; make every model call through `call`."""

    def __init__(self, cache: ModelCache, ledger: RunLedger, *, replay: bool) -> None:
        self._cache = cache
        self._ledger = ledger
        self._replay = replay
        self._lock = threading.Lock()
        self._input_tokens = 0
        self._output_tokens = 0
        self._cost_usd = 0.0
        self._all_hits = True
        self._recorded_duration_ms = 0.0
        self._elapsed_ms = 0.0

    def call(
        self,
        *,
        model: str,
        prompt: JsonValue,
        params: Mapping[str, JsonValue],
        perform: ModelCall,
    ) -> JsonValue:
        """Return the cached response, or run `perform` (never in replay mode) and cache it.

        `perform` returns the JSON-serialisable response and its `Usage`. Put a `repeat` index
        (and the attempt number on retries) into `params` to get independent samples.
        """
        started = time.perf_counter()
        try:
            entry, hit = self._fetch(model, prompt, params, perform)
        finally:
            self._add_elapsed(time.perf_counter() - started)
        self._record(entry, hit)
        self._ledger.add_cost(entry.usage.cost_usd)
        return entry.response

    def usage(self) -> AttemptUsage:
        with self._lock:
            return AttemptUsage(
                input_tokens=self._input_tokens,
                output_tokens=self._output_tokens,
                cost_usd=self._cost_usd,
                all_cache_hits=self._all_hits,
                recorded_duration_ms=self._recorded_duration_ms,
                elapsed_ms=self._elapsed_ms,
            )

    def _fetch(
        self,
        model: str,
        prompt: JsonValue,
        params: Mapping[str, JsonValue],
        perform: ModelCall,
    ) -> tuple[CacheEntry, bool]:
        key = cache_key(model, prompt, params)
        self._ledger.reserve_call()
        cached = self._cache.get(key)
        if cached is not None:
            return cached, True
        if self._replay:
            raise ReplayMissError(f"no cached response for model {model!r}, key {key}")
        entry = self._perform(perform)
        self._cache.put(key, entry)
        return entry, False

    @staticmethod
    def _perform(perform: ModelCall) -> CacheEntry:
        started = time.perf_counter()
        response, usage = perform()
        duration_ms = round((time.perf_counter() - started) * 1000, 3)
        return CacheEntry(response=response, usage=usage, duration_ms=duration_ms)

    def _add_elapsed(self, seconds: float) -> None:
        with self._lock:
            self._elapsed_ms += seconds * 1000

    def _record(self, entry: CacheEntry, hit: bool) -> None:
        with self._lock:
            self._input_tokens += entry.usage.input_tokens
            self._output_tokens += entry.usage.output_tokens
            self._cost_usd += entry.usage.cost_usd
            self._recorded_duration_ms += entry.duration_ms
            self._all_hits = self._all_hits and hit
