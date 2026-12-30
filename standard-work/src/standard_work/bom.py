"""Parts and bills of material, as reference data beside the documents.

A standard work document names the parts it applies to (``part_numbers``) and nothing more. What
those parts are made of lives in two kinds of file under ``data/seed/parts``:

* ``parts.yaml``: the part master, one entry per part number (description, make or buy, unit).
* ``bom/<part>.rev-<R>.yaml``: one revision of a single-level bill of material. Each line names a
  component, a quantity, and the **operation** that consumes it.

Everything else is derived, never typed twice: the "materials at this operation" table on a sheet,
``sw bom`` and ``sw where-used``. A document pins the BOM revision it was written against in
``references.bom`` (one revision per part), so a BOM change is visible as a change to that pin,
which is quality-critical.
"""

from __future__ import annotations

import datetime as dt
import os
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Annotated, Any

import yaml
from pydantic import Field, StringConstraints, ValidationError, model_validator

from .library import DocumentLibrary
from .models import Document, PartNumber, Revision, Status, Text, _Model, revision_index
from .yamlio import load_yaml

BOM_FILE_NAME = "{part_no}.rev-{revision}.yaml"
PARTS_FILE = "parts.yaml"

Uom = Annotated[str, StringConstraints(pattern=r"^[A-Za-z][A-Za-z0-9./µ-]{0,11}$")]


class PartKind(StrEnum):
    MAKE = "make"
    BUY = "buy"


class Part(_Model):
    part_no: PartNumber
    description: Text
    kind: PartKind
    uom: Uom = "ea"


class PartMaster(_Model):
    parts: list[Part] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique(self) -> PartMaster:
        numbers = [p.part_no for p in self.parts]
        dupes = sorted({n for n in numbers if numbers.count(n) > 1})
        if dupes:
            raise ValueError(f"parts: part numbers must be unique: {', '.join(dupes)}")
        return self


class BomLine(_Model):
    component: PartNumber
    qty: float = Field(gt=0)
    uom: Uom
    operation: int = Field(ge=0)
    note: Text | None = None


class Bom(_Model):
    """One revision of the single-level bill of material of one part."""

    part_no: PartNumber
    revision: Revision
    effective: dt.date
    lines: list[BomLine] = Field(min_length=1)

    @model_validator(mode="after")
    def _integrity(self) -> Bom:
        problems = []
        seen: set[tuple[str, int]] = set()
        for line in self.lines:
            if line.component == self.part_no:
                problems.append(f"lines: {line.component} cannot be a component of itself")
            key = (line.component, line.operation)
            if key in seen:
                problems.append(
                    f"lines: {line.component} is listed twice for operation {line.operation}"
                )
            seen.add(key)
        if problems:
            raise ValueError("\n".join(problems))
        return self


@dataclass(frozen=True)
class Usage:
    """A component used by a parent part, from the parent's BOM."""

    parent: str
    bom_revision: str
    line: BomLine


@dataclass(frozen=True)
class MaterialLine:
    component: str
    description: str
    kind: str
    qty: float
    uom: str
    note: str | None


@dataclass(frozen=True)
class PartMaterials:
    """What one part of a document consumes at the document's operation, from its pinned BOM."""

    part_no: str
    description: str
    bom_revision: str
    lines: tuple[MaterialLine, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "part_no": self.part_no,
            "description": self.description,
            "bom_revision": self.bom_revision,
            "lines": [vars(line) for line in self.lines],
        }


@dataclass
class SourceProblems:
    source: str
    errors: list[str] = field(default_factory=list)


def default_parts_dir() -> Path:
    """``SW_PARTS_DIR`` if set, else ``data/seed/parts`` in this repository."""
    env = os.environ.get("SW_PARTS_DIR")
    if env:
        return Path(env)
    return Path(__file__).resolve().parents[3] / "data" / "seed" / "parts"


def _format(exc: ValidationError) -> list[str]:
    out: list[str] = []
    for err in exc.errors():
        where = ".".join(str(p) for p in err["loc"])
        for line in err["msg"].removeprefix("Value error, ").split("\n"):
            out.append(f"{where}: {line}" if where else line)
    return out


class PartsLibrary:
    """The part master and every BOM revision under one directory."""

    def __init__(
        self,
        master: PartMaster | None = None,
        boms: list[Bom] | None = None,
        root: Path | None = None,
    ):
        self.root = root
        self.master = master
        self.boms = sorted(boms or [], key=lambda b: (b.part_no, revision_index(b.revision)))

    # --- loading ---------------------------------------------------------------------------

    @classmethod
    def load(cls, root: str | Path | None = None) -> tuple[PartsLibrary, list[SourceProblems]]:
        """Read a parts directory. Files that do not validate are reported, not raised."""
        root = Path(root) if root is not None else default_parts_dir()
        problems: list[SourceProblems] = []
        master: PartMaster | None = None
        master_path = root / PARTS_FILE
        if master_path.is_file():
            entry = SourceProblems(str(master_path))
            problems.append(entry)
            try:
                master = PartMaster.model_validate(load_yaml(master_path))
            except (yaml.YAMLError, OSError, UnicodeDecodeError) as exc:
                entry.errors.append(f"cannot read YAML: {exc}")
            except ValidationError as exc:
                entry.errors.extend(_format(exc))
        else:
            problems.append(SourceProblems(str(master_path), [f"{PARTS_FILE} not found"]))
        boms: list[Bom] = []
        bom_dir = root / "bom"
        for path in sorted(bom_dir.glob("*.yaml")) if bom_dir.is_dir() else []:
            entry = SourceProblems(str(path))
            problems.append(entry)
            try:
                bom = Bom.model_validate(load_yaml(path))
            except (yaml.YAMLError, OSError, UnicodeDecodeError) as exc:
                entry.errors.append(f"cannot read YAML: {exc}")
                continue
            except ValidationError as exc:
                entry.errors.extend(_format(exc))
                continue
            expected = BOM_FILE_NAME.format(part_no=bom.part_no, revision=bom.revision)
            if path.name != expected:
                entry.errors.append(f"file name should be {expected}")
            boms.append(bom)
        library = cls(master, boms, root)
        by_source = {entry.source: entry for entry in problems}
        for source, message in library.cross_file_problems():
            if source not in by_source:
                by_source[source] = SourceProblems(source)
                problems.append(by_source[source])
            by_source[source].errors.append(message)
        return library, problems

    # --- lookups ---------------------------------------------------------------------------

    def part(self, part_no: str) -> Part | None:
        if self.master is None:
            return None
        return next((p for p in self.master.parts if p.part_no == part_no), None)

    def revisions(self, part_no: str) -> list[Bom]:
        """Every BOM revision on file for a part, oldest first."""
        return [b for b in self.boms if b.part_no == part_no]

    def get(self, part_no: str, revision: str) -> Bom | None:
        return next((b for b in self.revisions(part_no) if b.revision == revision), None)

    def current(self, part_no: str) -> Bom | None:
        """The latest BOM revision of a part."""
        revs = self.revisions(part_no)
        return revs[-1] if revs else None

    def where_used(self, component: str) -> list[Usage]:
        """Every parent whose current BOM lists ``component``, with the line that does."""
        out: list[Usage] = []
        for parent in sorted({b.part_no for b in self.boms}):
            bom = self.current(parent)
            if bom is not None:
                out.extend(
                    Usage(parent, bom.revision, ln) for ln in bom.lines if ln.component == component
                )
        return out

    # --- integrity -------------------------------------------------------------------------

    def _source(self, name: str) -> str:
        return str((self.root or Path()) / name)

    def cross_file_problems(self) -> list[tuple[str, str]]:
        """(source, message) for problems that need more than one file to see."""
        out: list[tuple[str, str]] = []
        if self.master is None:
            return out
        known = {p.part_no for p in self.master.parts}
        first_seen: set[tuple[str, str]] = set()
        for bom in self.boms:
            source = self._source(
                f"bom/{BOM_FILE_NAME.format(part_no=bom.part_no, revision=bom.revision)}"
            )
            key = (bom.part_no, bom.revision)
            if key in first_seen:
                out.append((source, f"{bom.part_no} revision {bom.revision} is defined twice"))
            first_seen.add(key)
            if bom.part_no not in known:
                out.append((source, f"part_no: {bom.part_no} is not in the part master"))
            out.extend(
                (source, f"lines: component {ln.component} is not in the part master")
                for ln in bom.lines
                if ln.component not in known
            )
        for cycle in self._cycles():
            out.append((self._source(PARTS_FILE), "bill of material cycle: " + " -> ".join(cycle)))
        return out

    def _cycles(self) -> list[list[str]]:
        """Cycles in the parent -> component graph of the current BOM revisions."""
        graph: dict[str, list[str]] = {}
        for part_no in sorted({b.part_no for b in self.boms}):
            bom = self.current(part_no)
            if bom is not None:
                graph[part_no] = sorted({ln.component for ln in bom.lines})
        found: list[list[str]] = []
        done: set[str] = set()

        def visit(node: str, trail: list[str]) -> None:
            for child in graph.get(node, []):
                if child in trail:
                    found.append([*trail[trail.index(child) :], child])
                elif child not in done:
                    visit(child, [*trail, child])
            done.add(node)

        for start in graph:
            if start not in done:
                visit(start, [start])
        return found


def materials_for(doc: Document, parts: PartsLibrary) -> list[PartMaterials]:
    """What a document's parts consume at its operation, from the BOM revision it pins."""
    out: list[PartMaterials] = []
    for part_no in doc.part_numbers:
        revision = doc.references.bom.get(part_no)
        bom = parts.get(part_no, revision) if revision else None
        if bom is None:
            continue
        lines = []
        for line in bom.lines:
            if line.operation != doc.operation:
                continue
            comp = parts.part(line.component)
            lines.append(
                MaterialLine(
                    line.component,
                    comp.description if comp else "",
                    comp.kind.value if comp else "",
                    line.qty,
                    line.uom,
                    line.note,
                )
            )
        if lines:
            part = parts.part(part_no)
            out.append(
                PartMaterials(part_no, part.description if part else "", bom.revision, tuple(lines))
            )
    return out


def document_problems(doc: Document, parts: PartsLibrary) -> tuple[list[str], list[str]]:
    """(errors, warnings) for one document's links to the part master and the BOMs.

    Every part number must be in the master. A part with BOM lines at the document's operation
    must have its BOM revision pinned in ``references.bom``, and the pin must exist. A pin behind
    the current BOM revision is a warning on any live document (not on an obsolete one).
    """
    errors: list[str] = []
    warnings: list[str] = []
    live = doc.status != Status.OBSOLETE
    for part_no in doc.part_numbers:
        if parts.part(part_no) is None:
            errors.append(f"part_numbers: {part_no} is not in the part master")
            continue
        pinned = doc.references.bom.get(part_no)
        current = parts.current(part_no)
        if pinned is not None:
            bom = parts.get(part_no, pinned)
            if bom is None:
                errors.append(f"references.bom[{part_no}]: BOM revision {pinned} does not exist")
                continue
            if not any(ln.operation == doc.operation for ln in bom.lines):
                warnings.append(
                    f"references.bom[{part_no}]: BOM revision {pinned} has no lines at "
                    f"operation {doc.operation}"
                )
            if (
                live
                and current is not None
                and revision_index(current.revision) > revision_index(pinned)
            ):
                warnings.append(
                    f"references.bom[{part_no}]: pinned to BOM revision {pinned}, "
                    f"current is {current.revision}"
                )
        elif current is not None and any(ln.operation == doc.operation for ln in current.lines):
            errors.append(
                f"references.bom[{part_no}]: {part_no} has BOM lines at operation "
                f"{doc.operation}; pin the BOM revision"
            )
    return errors, warnings


@dataclass(frozen=True)
class WhereUsed:
    part_no: str
    description: str
    as_part: tuple[Document, ...]
    as_component: tuple[tuple[Usage, tuple[Document, ...]], ...]

    def to_dict(self) -> dict[str, Any]:
        def ref(doc: Document) -> dict[str, Any]:
            return {"doc_id": doc.doc_id, "revision": doc.revision, "operation": doc.operation}

        return {
            "part_no": self.part_no,
            "description": self.description,
            "documents_for_this_part": [ref(d) for d in self.as_part],
            "used_as_component_in": [
                {
                    "parent": use.parent,
                    "bom_revision": use.bom_revision,
                    "operation": use.line.operation,
                    "qty": use.line.qty,
                    "uom": use.line.uom,
                    "documents": [ref(d) for d in docs],
                }
                for use, docs in self.as_component
            ],
        }


def documents_for_part(part_no: str, docs: DocumentLibrary) -> list[Document]:
    """The released documents that apply to a part: it is one of their ``part_numbers``."""
    out = []
    for doc_id in docs.doc_ids():
        current = docs.current(doc_id)
        if current is not None and part_no in current.part_numbers:
            out.append(current)
    return out


def where_used(part_no: str, parts: PartsLibrary, docs: DocumentLibrary) -> WhereUsed:
    """Which documents govern a part, and which parent parts consume it (with their documents)."""
    as_component = []
    for use in parts.where_used(part_no):
        governing = [
            d for d in documents_for_part(use.parent, docs) if d.operation == use.line.operation
        ]
        as_component.append((use, tuple(governing)))
    part = parts.part(part_no)
    return WhereUsed(
        part_no,
        part.description if part else "",
        tuple(documents_for_part(part_no, docs)),
        tuple(as_component),
    )
