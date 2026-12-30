"""Pydantic v2 models for a standard work document.

The template follows the TWI Job Instruction breakdown (important step / key points / reason), plus
time per step, a built-in-quality check and revision control. One YAML file holds one revision of
one document. The JSON Schema in ``schema/standard-work.schema.json`` is generated from these
models; rules that JSON Schema cannot express (cross-field integrity) live in
``Document.integrity_problems``.
"""

from __future__ import annotations

import datetime as dt
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from .roles import Role

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
DocId = Annotated[str, StringConstraints(pattern=r"^SW-[A-Z]{2,4}-\d{3}$")]
Revision = Annotated[str, StringConstraints(pattern=r"^[A-Z]{1,2}$")]
StepId = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,31}$")]
ToolId = Annotated[str, StringConstraints(pattern=r"^[A-Z]{1,4}-\d{2,5}$")]
PartNumber = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")]
LangCode = Annotated[str, StringConstraints(pattern=r"^[a-z]{2}$")]
# A relative path to a picture: no scheme, no leading slash, no ".." segment, a known extension.
ImagePath = Annotated[
    str,
    StringConstraints(
        pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]*(?:/[A-Za-z0-9][A-Za-z0-9_-]*)*"
        r"\.(?:jpe?g|png|svg|webp|gif)$"
    ),
]


class KeyPointType(StrEnum):
    SAFETY = "safety"
    QUALITY = "quality"
    TECHNIQUE = "technique"
    ERGONOMIC = "ergonomic"


class Status(StrEnum):
    DRAFT = "draft"
    IN_REVIEW = "in_review"
    TRIAL = "trial"
    RELEASED = "released"
    OBSOLETE = "obsolete"


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Tool(_Model):
    """A tool, fixture or gauge in the document's catalog. Steps refer to it by id."""

    id: ToolId
    name: Text
    gauge: bool = False
    image: ImagePath | None = None


class References(_Model):
    pfmea: Text | None = None
    control_plan: Text | None = None
    drawing: Text | None = None
    bom: dict[PartNumber, Revision] = Field(default_factory=dict)


class KeyPoint(_Model):
    text: Text
    type: KeyPointType
    kc: bool = False


class StepTime(_Model):
    manual: float = Field(ge=0)
    auto: float = Field(default=0, ge=0)
    walk: float = Field(default=0, ge=0)


class Check(_Model):
    characteristic: Text
    gauge: ToolId | None = None
    frequency: Text
    reaction: Text


class Image(_Model):
    src: ImagePath
    caption: Text


class Step(_Model):
    n: int = Field(ge=1)
    id: StepId | None = None
    what: Text
    key_points: list[KeyPoint] = Field(default_factory=list)
    why: Text
    time_s: StepTime
    check: Check | None = None
    images: list[Image] = Field(default_factory=list)
    tools: list[ToolId] = Field(default_factory=list)
    gauges: list[ToolId] = Field(default_factory=list)

    @property
    def key(self) -> str:
        """Identity of the step across revisions: its id if the document has ids, else its n."""
        return self.id if self.id is not None else str(self.n)

    @property
    def all_gauges(self) -> list[str]:
        """The gauges used in this step: those listed, plus the one its check names."""
        out = list(self.gauges)
        if self.check is not None and self.check.gauge and self.check.gauge not in out:
            out.append(self.check.gauge)
        return out


class HistoryEntry(_Model):
    rev: Revision
    date: dt.date
    change: Text
    suggestion: Annotated[str, StringConstraints(pattern=r"^SW-\d{4}-\d{4}$")] | None = None


class StepTranslation(_Model):
    step: Text
    what: Text | None = None
    why: Text | None = None
    key_points: list[Text] = Field(default_factory=list)
    captions: list[Text] = Field(default_factory=list)


class Translation(_Model):
    title: Text | None = None
    hazards: list[Text] = Field(default_factory=list)
    ppe: list[Text] = Field(default_factory=list)
    tools: dict[ToolId, Text] = Field(default_factory=dict)
    steps: list[StepTranslation] = Field(default_factory=list)


class Document(_Model):
    doc_id: DocId
    title: Text
    area: Text
    cell: Text
    operation: int = Field(ge=0)
    part_numbers: list[PartNumber] = Field(min_length=1)
    revision: Revision
    status: Status
    effective: dt.date | None = None
    owner_role: Role
    takt_s: float = Field(gt=0)
    standard_wip: int = Field(ge=0)
    ppe: list[Text] = Field(default_factory=list)
    hazards: list[Text] = Field(default_factory=list)
    tools: list[Tool] = Field(default_factory=list)
    references: References = Field(default_factory=References)
    steps: list[Step] = Field(min_length=1)
    history: list[HistoryEntry] = Field(default_factory=list)
    translations: dict[LangCode, Translation] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _integrity(self) -> Document:
        problems = self.integrity_problems()
        if problems:
            raise ValueError("\n".join(problems))
        return self

    def step_by_key(self, key: str) -> Step | None:
        return next((s for s in self.steps if s.key == key), None)

    def tool_by_id(self, tool_id: str) -> Tool | None:
        return next((t for t in self.tools if t.id == tool_id), None)

    @property
    def uses_step_ids(self) -> bool:
        return all(s.id is not None for s in self.steps)

    def integrity_problems(self) -> list[str]:
        """Rules a JSON Schema cannot state. Each is one human-readable sentence."""
        problems: list[str] = []

        ids = [s.id for s in self.steps]
        if any(i is not None for i in ids) and any(i is None for i in ids):
            problems.append("steps: give every step an id or none of them")
        given = [i for i in ids if i is not None]
        if len(given) != len(set(given)):
            problems.append("steps: step ids must be unique")
        numbers = [s.n for s in self.steps]
        if any(b <= a for a, b in zip(numbers, numbers[1:], strict=False)):
            problems.append("steps: step numbers (n) must be unique and increase down the list")

        tool_ids = [t.id for t in self.tools]
        if len(tool_ids) != len(set(tool_ids)):
            problems.append("tools: tool ids must be unique")
        for step in self.steps:
            if step.check is not None and step.check.gauge is not None:
                tool = self.tool_by_id(step.check.gauge)
                if tool is None or not tool.gauge:
                    problems.append(
                        f"steps[{step.key}].check.gauge: {step.check.gauge} is not a gauge tool "
                        "listed in tools"
                    )
        problems.extend(self._step_equipment_problems())

        for name in ("part_numbers", "ppe", "hazards"):
            values = getattr(self, name)
            if len(values) != len(set(values)):
                problems.append(f"{name}: entries must be unique")
        for part in self.references.bom:
            if part not in self.part_numbers:
                problems.append(f"references.bom: {part} is not in part_numbers")

        if self.status in (Status.RELEASED, Status.OBSOLETE) and self.effective is None:
            problems.append(f"effective: required when status is {self.status.value}")

        current = revision_index(self.revision)
        revs = [h.rev for h in self.history]
        if len(revs) != len(set(revs)):
            problems.append("history: each revision may appear once")
        for h in self.history:
            if revision_index(h.rev) > current:
                problems.append(f"history: revision {h.rev} is later than the document revision")

        problems.extend(self._translation_problems())
        return problems

    def _step_equipment_problems(self) -> list[str]:
        """Each step's pictures, tools and gauges must be unique and must exist in the catalog."""
        problems: list[str] = []
        for step in self.steps:
            where = f"steps[{step.key}]"
            sources = [img.src for img in step.images]
            if len(sources) != len(set(sources)):
                problems.append(f"{where}.images: the same picture is listed twice")
            for field, want_gauge in (("tools", False), ("gauges", True)):
                listed = getattr(step, field)
                if len(listed) != len(set(listed)):
                    problems.append(f"{where}.{field}: entries must be unique")
                for tool_id in listed:
                    tool = self.tool_by_id(tool_id)
                    if tool is None:
                        problems.append(f"{where}.{field}: {tool_id} is not listed in tools")
                    elif tool.gauge != want_gauge:
                        kind = "a gauge" if tool.gauge else "not a gauge"
                        other = "gauges" if tool.gauge else "tools"
                        problems.append(
                            f"{where}.{field}: {tool_id} is {kind}; list it under {other}"
                        )
        return problems

    def _translation_problems(self) -> list[str]:
        problems: list[str] = []
        for lang, tr in self.translations.items():
            where = f"translations.{lang}"
            if lang == "en":
                problems.append(f"{where}: the document itself is the English text")
            if tr.hazards and len(tr.hazards) != len(self.hazards):
                problems.append(f"{where}.hazards: expected {len(self.hazards)} entries")
            if tr.ppe and len(tr.ppe) != len(self.ppe):
                problems.append(f"{where}.ppe: expected {len(self.ppe)} entries")
            for tool_id in tr.tools:
                if self.tool_by_id(tool_id) is None:
                    problems.append(f"{where}.tools: unknown tool {tool_id}")
            seen: set[str] = set()
            for st in tr.steps:
                base = self.step_by_key(st.step)
                if base is None:
                    problems.append(f"{where}.steps: unknown step {st.step}")
                    continue
                if st.step in seen:
                    problems.append(f"{where}.steps: step {st.step} translated twice")
                seen.add(st.step)
                if st.key_points and len(st.key_points) != len(base.key_points):
                    expected = len(base.key_points)
                    problems.append(
                        f"{where}.steps[{st.step}].key_points: expected {expected} entries"
                    )
                if st.captions and len(st.captions) != len(base.images):
                    expected = len(base.images)
                    problems.append(
                        f"{where}.steps[{st.step}].captions: expected {expected} entries"
                    )
        return problems


def revision_index(rev: str) -> int:
    """A=1 ... Z=26, AA=27 ..."""
    n = 0
    for ch in rev:
        n = n * 26 + (ord(ch) - 64)
    return n


def revision_from_index(index: int) -> str:
    letters = ""
    while index > 0:
        index, rem = divmod(index - 1, 26)
        letters = chr(65 + rem) + letters
    return letters


def next_revision(rev: str) -> str:
    """The revision letter that follows ``rev``: C -> D, Z -> AA."""
    return revision_from_index(revision_index(rev) + 1)
