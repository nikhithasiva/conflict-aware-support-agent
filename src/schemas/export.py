"""Write the JSON Schema the demo page's TypeScript types are generated from."""

import json
from pathlib import Path

from pydantic.json_schema import JsonSchemaValue

from schemas.bundle import WebBundle

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT_DIRECTORY = REPOSITORY_ROOT / "web" / "schemas"
BUNDLE_SCHEMA_FILENAME = "WebBundle.json"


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


def build_bundle_schema() -> JsonSchemaValue:
    """JSON Schema of WebBundle; it references every type the page needs."""
    schema = WebBundle.model_json_schema()
    _drop_property_titles(schema)
    return schema


def export_schemas(output_directory: Path) -> list[Path]:
    """Write the schema files into `output_directory` and return their paths."""
    output_directory.mkdir(parents=True, exist_ok=True)
    bundle_path = output_directory / BUNDLE_SCHEMA_FILENAME
    bundle_path.write_text(json.dumps(build_bundle_schema(), indent=2) + "\n", encoding="utf-8")
    return [bundle_path]


def main() -> int:
    for path in export_schemas(DEFAULT_OUTPUT_DIRECTORY):
        print(f"wrote {path.relative_to(REPOSITORY_ROOT)}")
    return 0
