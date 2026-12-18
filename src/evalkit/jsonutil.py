"""Helpers for working with plain JSON objects and pydantic models alike."""

from pydantic import BaseModel, JsonValue

JsonObject = dict[str, JsonValue]


def to_json_object(value: object) -> JsonObject:
    """Return `value` as a JSON object: pydantic models are dumped with `mode="json"`."""
    if isinstance(value, BaseModel):
        return dict(value.model_dump(mode="json"))
    if isinstance(value, dict) and all(isinstance(key, str) for key in value):
        return dict(value)
    raise TypeError(f"expected a JSON object or a pydantic model, got {type(value).__name__}")
