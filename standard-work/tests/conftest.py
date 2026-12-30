"""Shared fixtures."""

from pathlib import Path

import pytest

from tests.paths import SEED_DIR


@pytest.fixture(scope="session")
def seed_dir() -> Path:
    return SEED_DIR


@pytest.fixture(scope="session")
def seed_files() -> list[Path]:
    return sorted(SEED_DIR.glob("*.yaml"))
