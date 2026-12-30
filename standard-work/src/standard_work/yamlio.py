"""YAML in and out. One file holds one revision of one document."""

from __future__ import annotations

from enum import Enum
from pathlib import Path
from typing import Any

import yaml

from .models import Document


class _UniqueKeyLoader(yaml.SafeLoader):
    """SafeLoader that refuses duplicate mapping keys instead of silently keeping the last one."""

    def construct_mapping(self, node, deep=False):
        seen = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=deep)
            if key in seen:
                raise yaml.constructor.ConstructorError(
                    "while constructing a mapping",
                    node.start_mark,
                    f"found duplicate key {key!r}",
                    key_node.start_mark,
                )
            seen.add(key)
        return super().construct_mapping(node, deep=deep)


def load_yaml_text(text: str) -> Any:
    return yaml.load(text, Loader=_UniqueKeyLoader)  # noqa: S506  (a SafeLoader subclass)


def load_yaml(path: str | Path) -> Any:
    return load_yaml_text(Path(path).read_text(encoding="utf-8"))


def load_document(path: str | Path) -> Document:
    """Load and validate one document file. Raises ``pydantic.ValidationError`` when invalid."""
    return Document.model_validate(load_yaml(path))


def _plain(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_plain(v) for v in value]
    return value


def document_to_plain(doc: Document) -> dict[str, Any]:
    """The document as plain Python data in template key order, without unset optional fields."""
    return _plain(doc.model_dump(mode="python", exclude_none=True))


def dump_yaml(doc: Document) -> str:
    return yaml.safe_dump(
        document_to_plain(doc),
        sort_keys=False,
        allow_unicode=True,
        width=100,
        default_flow_style=False,
    )


def write_document(doc: Document, path: str | Path) -> None:
    Path(path).write_text(dump_yaml(doc), encoding="utf-8", newline="\n")
