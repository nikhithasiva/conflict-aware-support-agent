import json
from pathlib import Path

from schemas.export import BUNDLE_SCHEMA_FILENAME, build_bundle_schema, export_schemas


def test_export_writes_bundle_schema(tmp_path: Path) -> None:
    written = export_schemas(tmp_path)
    assert written == [tmp_path / BUNDLE_SCHEMA_FILENAME]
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


def test_page_bundle_is_the_bundle_fixture(repository_root: Path) -> None:
    fixture = repository_root / "tests" / "fixtures" / "bundle.json"
    page_copy = repository_root / "web" / "public" / "data" / "bundle.json"
    assert page_copy.read_text() == fixture.read_text()
