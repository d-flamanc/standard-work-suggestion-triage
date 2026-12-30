"""Locations used by the tests."""

from pathlib import Path

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = PACKAGE_ROOT.parent
SEED_DIR = REPO_ROOT / "data" / "seed" / "documents"
INVALID_DIR = PACKAGE_ROOT / "examples" / "invalid"
