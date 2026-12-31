"""Write the JSON Schema the demo page's TypeScript types are generated from."""

import json
from pathlib import Path

from pydantic import BaseModel
from pydantic.json_schema import JsonSchemaValue

from schemas.actions_bundle import ActionsBundle
from schemas.bundle import WebBundle

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT_DIRECTORY = REPOSITORY_ROOT / "web" / "schemas"
BUNDLE_SCHEMA_FILENAME = "WebBundle.json"
ACTIONS_SCHEMA_FILENAME = "ActionsBundle.json"


def _drop_property_titles(node: object) -> None:
    """Remove the per-field `title` pydantic adds.

    json-schema-to-typescript turns each titled field into a numbered type alias such as
    `Title1`, which buries the real types.
    """
    if isinstance(node, dict):
        properties = node.get("properties")
        if isinstance(properties, dict):
            for property_schema in properties.values():
                if isinstance(property_schema, dict):
                    property_schema.pop("title", None)
        for child in node.values():
            _drop_property_titles(child)
    elif isinstance(node, list):
        for child in node:
            _drop_property_titles(child)


def _schema_of(model: type[BaseModel]) -> JsonSchemaValue:
    schema = model.model_json_schema()
    _drop_property_titles(schema)
    return schema


def build_bundle_schema() -> JsonSchemaValue:
    """JSON Schema of WebBundle; it references every type the page needs."""
    return _schema_of(WebBundle)


def build_actions_schema() -> JsonSchemaValue:
    """JSON Schema of ActionsBundle, the page's second data file."""
    return _schema_of(ActionsBundle)


def export_schemas(output_directory: Path) -> list[Path]:
    """Write the schema files into `output_directory` and return their paths."""
    output_directory.mkdir(parents=True, exist_ok=True)
    schemas = {
        BUNDLE_SCHEMA_FILENAME: build_bundle_schema(),
        ACTIONS_SCHEMA_FILENAME: build_actions_schema(),
    }
    paths = []
    for filename, schema in schemas.items():
        path = output_directory / filename
        path.write_text(json.dumps(schema, indent=2) + "\n", encoding="utf-8")
        paths.append(path)
    return paths


def main() -> int:
    for path in export_schemas(DEFAULT_OUTPUT_DIRECTORY):
        print(f"wrote {path.relative_to(REPOSITORY_ROOT)}")
    return 0
