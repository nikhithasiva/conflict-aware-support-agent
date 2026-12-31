import json
from pathlib import Path

from schemas.actions_bundle import ActionsBundle
from schemas.bundle import WebBundle
from schemas.export import (
    ACTIONS_SCHEMA_FILENAME,
    BUNDLE_SCHEMA_FILENAME,
    build_actions_schema,
    build_bundle_schema,
    export_schemas,
)


def test_export_writes_both_schemas(tmp_path: Path) -> None:
    written = export_schemas(tmp_path)
    assert written == [tmp_path / BUNDLE_SCHEMA_FILENAME, tmp_path / ACTIONS_SCHEMA_FILENAME]
    assert json.loads(written[1].read_text())["title"] == "ActionsBundle"
    schema = json.loads(written[0].read_text())
    assert schema["title"] == "WebBundle"
    assert {"Ticket", "TraceEvent", "Report", "PipelineResult", "CheckOutput"} <= set(
        schema["$defs"]
    )


def test_committed_schema_is_up_to_date(repository_root: Path) -> None:
    committed = json.loads(
        (repository_root / "web" / "schemas" / BUNDLE_SCHEMA_FILENAME).read_text()
    )
    assert committed == build_bundle_schema()


def test_page_bundle_is_a_valid_bundle(repository_root: Path) -> None:
    """The page bundle is the `export-web` target, so it may be the fixture or a real export."""
    page_copy = repository_root / "web" / "public" / "data" / "bundle.json"
    WebBundle.model_validate_json(page_copy.read_text())


def test_committed_actions_schema_is_up_to_date(repository_root: Path) -> None:
    committed = json.loads(
        (repository_root / "web" / "schemas" / ACTIONS_SCHEMA_FILENAME).read_text()
    )
    assert committed == build_actions_schema()


def test_page_actions_bundle_is_valid(repository_root: Path) -> None:
    page_copy = repository_root / "web" / "public" / "data" / "actions.json"
    ActionsBundle.model_validate_json(page_copy.read_text())
