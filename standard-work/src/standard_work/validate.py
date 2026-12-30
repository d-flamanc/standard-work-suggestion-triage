"""Validation of standard work documents.

Three layers, all reported together:

1. The Pydantic models (types, patterns, cross-field integrity rules).
2. The published JSON Schema, which must accept everything the models accept.
3. Cross-file rules for a directory of documents: one file per revision, one released revision.

Errors make a document invalid. Warnings are advice for the document owner (cycle time over takt, a
step with no key points) and never block a document.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator
from pydantic import ValidationError

from .bom import PartsLibrary, document_problems
from .metrics import takt_check
from .models import Document, KeyPointType, Status, revision_index
from .schema import json_schema
from .yamlio import load_yaml

FILE_NAME = "{doc_id}.rev-{revision}.yaml"


@dataclass
class Report:
    source: str
    document: Document | None = None
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def _format_errors(exc: ValidationError) -> list[str]:
    out: list[str] = []
    for err in exc.errors():
        where = ".".join(str(part) for part in err["loc"])
        message = err["msg"].removeprefix("Value error, ")
        for line in message.split("\n"):
            out.append(f"{where}: {line}" if where else line)
    return out


def _schema_errors(data: Any) -> list[str]:
    instance = json.loads(json.dumps(data, default=str))
    validator = Draft202012Validator(json_schema())
    return [
        f"{'.'.join(str(p) for p in e.absolute_path) or '<root>'}: {e.message}"
        for e in validator.iter_errors(instance)
    ]


def lint(doc: Document) -> list[str]:
    """Advice that does not make a document invalid."""
    out: list[str] = []
    if [s.n for s in doc.steps] != list(range(1, len(doc.steps) + 1)):
        out.append("steps are not numbered 1..N without gaps")
    check = takt_check(doc)
    if check.exceeds:
        out.append(f"operator cycle time {check.cycle_time_s:g} s exceeds takt {check.takt_s:g} s")
    used_tools = {t for s in doc.steps for t in (*s.tools, *s.all_gauges)}
    for tool in doc.tools:
        if tool.id not in used_tools:
            kind = "gauge" if tool.gauge else "tool"
            out.append(f"tools: {kind} {tool.id} is not used by any step")
    for step in doc.steps:
        if not step.key_points:
            out.append(f"steps[{step.key}]: no key points")
        if step.time_s.manual + step.time_s.auto + step.time_s.walk == 0:
            out.append(f"steps[{step.key}]: time is zero")
        for i, kp in enumerate(step.key_points):
            if kp.kc and kp.type in (KeyPointType.TECHNIQUE, KeyPointType.ERGONOMIC):
                out.append(
                    f"steps[{step.key}].key_points[{i}]: kc is set on a {kp.type.value} key point"
                )
    for lang, tr in doc.translations.items():
        done = {st.step for st in tr.steps}
        missing = [s.key for s in doc.steps if s.key not in done]
        if tr.title is None:
            out.append(f"translations.{lang}: title is not translated")
        if missing:
            out.append(f"translations.{lang}: steps not translated: {', '.join(missing)}")
    if (
        doc.status == Status.RELEASED
        and revision_index(doc.revision) > 1
        and all(h.rev != doc.revision for h in doc.history)
    ):
        out.append(f"history: no entry for revision {doc.revision}")
    return out


def validate_data(data: Any, source: str = "<data>") -> Report:
    report = Report(source)
    try:
        report.document = Document.model_validate(data)
    except ValidationError as exc:
        report.errors.extend(_format_errors(exc))
        return report
    report.errors.extend(f"schema drift: {e}" for e in _schema_errors(data))
    report.warnings.extend(lint(report.document))
    return report


def validate_file(path: str | Path, asset_root: Path | None = None) -> Report:
    path = Path(path)
    try:
        data = load_yaml(path)
    except (yaml.YAMLError, OSError, UnicodeDecodeError) as exc:
        return Report(str(path), errors=[f"cannot read YAML: {exc}"])
    if not isinstance(data, dict):
        return Report(str(path), errors=["the file must hold one YAML mapping"])
    report = validate_data(data, source=str(path))
    doc = report.document
    if doc is None:
        return report
    expected = FILE_NAME.format(doc_id=doc.doc_id, revision=doc.revision)
    if path.name != expected:
        report.errors.append(f"file name should be {expected}")
    if asset_root is not None:
        report.errors.extend(_missing_assets(doc, asset_root))
    return report


def _missing_assets(doc: Document, asset_root: Path) -> list[str]:
    out: list[str] = []
    for step in doc.steps:
        for image in step.images:
            if not (asset_root / image.src).is_file():
                out.append(f"steps[{step.key}].images[{image.src}]: not found under {asset_root}")
    for tool in doc.tools:
        if tool.image and not (asset_root / tool.image).is_file():
            out.append(f"tools[{tool.id}].image: {tool.image} not found under {asset_root}")
    return out


def expand_paths(paths: list[str | Path]) -> list[Path]:
    files: list[Path] = []
    for raw in paths:
        p = Path(raw)
        files.extend(sorted(p.rglob("*.yaml")) if p.is_dir() else [p])
    return files


def validate_parts(root: str | Path | None = None) -> tuple[PartsLibrary, list[Report]]:
    """Validate the part master and every BOM file under a parts directory."""
    library, problems = PartsLibrary.load(root)
    return library, [Report(p.source, errors=list(p.errors)) for p in problems]


def validate_paths(
    paths: list[str | Path], asset_root: Path | None = None, parts: PartsLibrary | None = None
) -> list[Report]:
    """Validate files and directories, then apply the cross-file rules.

    With a parts library, each document is also checked against the part master and the BOMs.
    """
    reports = [validate_file(f, asset_root) for f in expand_paths(paths)]
    seen: dict[tuple[str, str], Report] = {}
    released: dict[str, list[Report]] = {}
    for rep in reports:
        doc = rep.document
        if doc is None:
            continue
        key = (doc.doc_id, doc.revision)
        if key in seen:
            rep.errors.append(f"{doc.doc_id} revision {doc.revision} is also in {seen[key].source}")
        seen[key] = rep
        if doc.status == Status.RELEASED:
            released.setdefault(doc.doc_id, []).append(rep)
        if parts is not None:
            errors, warnings = document_problems(doc, parts)
            rep.errors.extend(errors)
            rep.warnings.extend(warnings)
    for doc_id, group in released.items():
        if len(group) > 1:
            for rep in group:
                rep.errors.append(f"{doc_id} has more than one released revision")
    return reports
