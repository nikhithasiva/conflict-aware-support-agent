"""File-backed cache of model calls, keyed by a hash of model, prompt and parameters."""

import hashlib
import json
import os
import tempfile
from collections.abc import Mapping
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, JsonValue


class Usage(BaseModel):
    """What one model call consumed."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)
    cost_usd: float = Field(default=0.0, ge=0)


class CacheEntry(BaseModel):
    """A recorded model call: the response, its usage and how long the real call took."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    response: JsonValue
    usage: Usage
    duration_ms: float = Field(ge=0)


def cache_key(model: str, prompt: JsonValue, params: Mapping[str, JsonValue]) -> str:
    """SHA-256 of the canonical JSON of (model, prompt, params)."""
    canonical = json.dumps(
        [model, prompt, dict(params)], sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class ModelCache:
    """One JSON file per key under `directory/<first two hex digits>/<key>.json`.

    Writes are atomic and the content is deterministic (sorted keys, no timestamps), so the
    directory can be committed and is safe to share between threads.
    """

    def __init__(self, directory: Path) -> None:
        self._directory = directory

    def get(self, key: str) -> CacheEntry | None:
        try:
            text = self._path(key).read_text(encoding="utf-8")
        except FileNotFoundError:
            return None
        return CacheEntry.model_validate_json(text)

    def put(self, key: str, entry: CacheEntry) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        content = json.dumps(entry.model_dump(mode="json"), sort_keys=True, indent=2) + "\n"
        descriptor, temporary_name = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                handle.write(content)
            os.replace(temporary_name, path)
        except BaseException:
            Path(temporary_name).unlink(missing_ok=True)
            raise

    def _path(self, key: str) -> Path:
        return self._directory / key[:2] / f"{key}.json"
