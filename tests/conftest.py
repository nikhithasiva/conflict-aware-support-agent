from pathlib import Path

import pytest

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def repository_root() -> Path:
    return REPOSITORY_ROOT


@pytest.fixture
def fixtures_directory() -> Path:
    return REPOSITORY_ROOT / "tests" / "fixtures"
