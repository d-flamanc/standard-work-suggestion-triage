"""A directory of standard work documents: one file per revision, found by document and revision."""

from __future__ import annotations

import os
from pathlib import Path

from .models import Document, Status, revision_index
from .yamlio import load_document


def default_documents_dir() -> Path:
    """``SW_DOCUMENTS_DIR`` if set, else ``data/seed/documents`` in this repository."""
    env = os.environ.get("SW_DOCUMENTS_DIR")
    if env:
        return Path(env)
    return Path(__file__).resolve().parents[3] / "data" / "seed" / "documents"


class DocumentLibrary:
    def __init__(self, root: str | Path | None = None):
        self.root = Path(root) if root is not None else default_documents_dir()
        self._docs: list[Document] | None = None

    def documents(self) -> list[Document]:
        if self._docs is None:
            loaded = [load_document(p) for p in sorted(self.root.rglob("*.yaml"))]
            self._docs = sorted(loaded, key=lambda d: (d.doc_id, revision_index(d.revision)))
        return self._docs

    def doc_ids(self) -> list[str]:
        return sorted({d.doc_id for d in self.documents()})

    def revisions(self, doc_id: str) -> list[Document]:
        """Every revision on file for a document, oldest first."""
        return [d for d in self.documents() if d.doc_id == doc_id]

    def get(self, doc_id: str, revision: str) -> Document | None:
        return next((d for d in self.revisions(doc_id) if d.revision == revision), None)

    def current(self, doc_id: str) -> Document | None:
        """The released revision of a document, or None if none is released."""
        released = [d for d in self.revisions(doc_id) if d.status == Status.RELEASED]
        return released[-1] if released else None
