"""harness and evalkit must import nothing else from this repository."""

import ast
from pathlib import Path

import pytest

SOURCE_ROOT = Path(__file__).resolve().parents[1] / "src"
REPOSITORY_PACKAGES = {"harness", "evalkit", "pipeline", "schemas", "store", "mcp_server"}


def imported_top_level_modules(source: str) -> set[str]:
    """Top-level names of every absolute import in `source`, including nested ones."""
    modules: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            modules.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module is not None:
            modules.add(node.module.split(".")[0])
    return modules


def forbidden_imports(package: str) -> dict[str, set[str]]:
    forbidden = REPOSITORY_PACKAGES - {package}
    violations: dict[str, set[str]] = {}
    for path in sorted((SOURCE_ROOT / package).rglob("*.py")):
        found = imported_top_level_modules(path.read_text(encoding="utf-8")) & forbidden
        if found:
            violations[str(path.relative_to(SOURCE_ROOT))] = found
    return violations


@pytest.mark.parametrize("package", ["harness", "evalkit"])
def test_isolated_package_imports_no_other_repository_package(package: str) -> None:
    assert forbidden_imports(package) == {}


def test_schemas_does_not_import_store() -> None:
    for path in (SOURCE_ROOT / "schemas").rglob("*.py"):
        assert "store" not in imported_top_level_modules(path.read_text(encoding="utf-8"))


def test_store_imports_neither_the_server_nor_the_pipeline() -> None:
    for path in (SOURCE_ROOT / "store").rglob("*.py"):
        found = imported_top_level_modules(path.read_text(encoding="utf-8"))
        assert not found & {"mcp_server", "pipeline"}, path.name


def test_scanner_detects_plain_nested_and_from_imports() -> None:
    source = (
        "import schemas.ticket\nfrom evalkit.models import Report\ndef f():\n    import pipeline\n"
    )
    assert imported_top_level_modules(source) == {"schemas", "evalkit", "pipeline"}


def test_scanner_ignores_relative_imports() -> None:
    assert imported_top_level_modules("from . import models\nfrom .models import X\n") == set()


def test_isolated_packages_exist() -> None:
    assert (SOURCE_ROOT / "harness" / "models.py").is_file()
    assert (SOURCE_ROOT / "evalkit" / "models.py").is_file()
