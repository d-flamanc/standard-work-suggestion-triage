"""The document library: revisions resolve by document, and the released revision is current."""

from __future__ import annotations

import shutil

from standard_work.library import DocumentLibrary
from tests.paths import SEED_DIR


def test_current_is_the_released_revision():
    lib = DocumentLibrary(SEED_DIR)
    assert [d.revision for d in lib.revisions("SW-LAP-010")] == ["B", "C"]
    assert lib.current("SW-LAP-010").revision == "C"
    assert lib.get("SW-LAP-010", "B").status.value == "obsolete"


def test_unknown_documents_and_revisions_resolve_to_nothing():
    lib = DocumentLibrary(SEED_DIR)
    assert lib.current("SW-XXX-999") is None
    assert lib.get("SW-LAP-010", "Z") is None


def test_a_document_with_no_released_revision_has_no_current(tmp_path):
    shutil.copy(SEED_DIR / "SW-LAP-010.rev-B.yaml", tmp_path)
    lib = DocumentLibrary(tmp_path)
    assert lib.doc_ids() == ["SW-LAP-010"]
    assert lib.current("SW-LAP-010") is None
