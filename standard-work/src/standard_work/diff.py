"""What a proposed revision touches.

``diff(base, proposed)`` returns one ``Change`` for every field path that differs. It compares the
two documents field by field and never looks at wording: whether a change is minor or safety is
decided later, from the path and the content on either side of it, by ``rules.py``.

Path syntax: ``steps[S06].check.gauge``, ``steps[S06].key_points[1].text``, ``tools[GA-0457]``,
``steps[S06].gauges[GA-0457]``, ``steps[S06].images[img/flat.jpg].caption``, ``ppe``,
``references.control_plan``, ``references.bom[EX-1001]``, ``translations[es].steps[S01].what``. A
step is named by its id when both documents give every step an id, otherwise by its number ``n``.
A step's pictures are named by their file, its tools and gauges by their ids.

Whole steps. Adding or removing a step touches every field in it: the step path, each scalar, each
key point (and its text, type and kc), each picture, tool and gauge, and each check field. A removed
step that had a check therefore touches ``steps[S03].check.*``, and a step with a safety key point
touches a safety key point.

Key points. They are aligned with a sequence matcher over (text, type, kc), so inserting one does
not make every later key point look changed. A changed key point is reported at its position in
the proposed document, a removed one at its position in the base. A change of order among key
points present on both sides is reported once, as ``steps[S02].key_points``.

Ignored: ``revision``, ``status``, ``effective`` and ``history`` belong to the workflow, not to an
edit, and ``doc_id`` must match (a mismatch raises).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Any

from .models import Check, Document, Image, KeyPoint, Step, Tool, Translation

ADDED = "added"
REMOVED = "removed"
CHANGED = "changed"
REORDERED = "reordered"

TAG_GAUGE = "tool:gauge"
TAG_KC = "key_point:kc"


@dataclass(frozen=True)
class Change:
    """One touched field path: the content on each side and the tags that drive classification."""

    path: str
    kind: str
    before: Any = None
    after: Any = None
    tags: tuple[str, ...] = ()

    def __str__(self) -> str:
        return self.path

    def to_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "kind": self.kind,
            "before": self.before,
            "after": self.after,
            "tags": list(self.tags),
        }


def paths(changes: Iterable[Change]) -> list[str]:
    return [c.path for c in changes]


def _key_point_tags(*points: KeyPoint | None) -> tuple[str, ...]:
    tags: set[str] = set()
    for kp in points:
        if kp is not None:
            tags.add(f"key_point:{kp.type.value}")
            if kp.kc:
                tags.add(TAG_KC)
    return tuple(sorted(tags))


def _tool_tags(*tools: Tool | None) -> tuple[str, ...]:
    return (TAG_GAUGE,) if any(t is not None and t.gauge for t in tools) else ()


def _kp_value(kp: KeyPoint) -> dict[str, Any]:
    return {"text": kp.text, "type": kp.type.value, "kc": kp.kc}


def _put(out: list[Change], path: str, kind: str, value: Any, tags: tuple[str, ...] = ()) -> None:
    """A path that exists on one side only."""
    if kind == REMOVED:
        out.append(Change(path, kind, before=value, tags=tags))
    else:
        out.append(Change(path, kind, after=value, tags=tags))


def _compare(
    out: list[Change], path: str, before: Any, after: Any, tags: tuple[str, ...] = ()
) -> None:
    if before != after:
        out.append(Change(path, CHANGED, before, after, tags))


def _check_value(check: Check) -> dict[str, Any]:
    return check.model_dump(mode="json")


def _whole_check(out: list[Change], base: str, check: Check, kind: str) -> None:
    _put(out, f"{base}.check", kind, _check_value(check))
    for name in ("characteristic", "gauge", "frequency", "reaction"):
        _put(out, f"{base}.check.{name}", kind, getattr(check, name))


def _whole_key_point(out: list[Change], base: str, index: int, kp: KeyPoint, kind: str) -> None:
    path = f"{base}.key_points[{index}]"
    tags = _key_point_tags(kp)
    _put(out, path, kind, _kp_value(kp), tags)
    _put(out, f"{path}.text", kind, kp.text, tags)
    _put(out, f"{path}.type", kind, kp.type.value, tags)
    _put(out, f"{path}.kc", kind, kp.kc, tags)


def _whole_image(out: list[Change], base: str, image: Image, kind: str) -> None:
    path = f"{base}.images[{image.src}]"
    _put(out, path, kind, image.model_dump(mode="json"))
    _put(out, f"{path}.src", kind, image.src)
    _put(out, f"{path}.caption", kind, image.caption)


def _whole_step(out: list[Change], key: str, step: Step, kind: str) -> None:
    base = f"steps[{key}]"
    _put(out, base, kind, step.model_dump(mode="json", exclude_none=True))
    _put(out, f"{base}.n", kind, step.n)
    if step.id is not None:
        _put(out, f"{base}.id", kind, step.id)
    _put(out, f"{base}.what", kind, step.what)
    _put(out, f"{base}.why", kind, step.why)
    for name in ("manual", "auto", "walk"):
        _put(out, f"{base}.time_s.{name}", kind, getattr(step.time_s, name))
    for i, kp in enumerate(step.key_points):
        _whole_key_point(out, base, i, kp, kind)
    if step.check is not None:
        _whole_check(out, base, step.check, kind)
    for image in step.images:
        _whole_image(out, base, image, kind)
    for name in ("tools", "gauges"):
        for tool_id in getattr(step, name):
            _put(out, f"{base}.{name}[{tool_id}]", kind, tool_id)


def _key_point_order(
    out: list[Change], base: str, before: list[KeyPoint], after: list[KeyPoint]
) -> None:
    """Key points that exist on both sides but changed their order relative to each other.

    The sequence matcher reports a swap as one key point added and one removed, and may call the
    safety one 'unchanged'. Reordering is reported on its own, tagged with the key points that
    actually changed position, so moving a safety key point is never classed below safety.
    """

    def sig(kp: KeyPoint) -> tuple[str, str, bool]:
        return (kp.text, kp.type.value, kp.kc)

    in_after = {sig(k) for k in after}
    in_before = {sig(k) for k in before}
    common_before = [k for k in before if sig(k) in in_after]
    common_after = [k for k in after if sig(k) in in_before]
    moved = [
        point
        for old, new in zip(common_before, common_after, strict=False)
        if sig(old) != sig(new)
        for point in (old, new)
    ]
    if moved:
        out.append(
            Change(
                f"{base}.key_points",
                REORDERED,
                [_kp_value(k) for k in common_before],
                [_kp_value(k) for k in common_after],
                _key_point_tags(*moved),
            )
        )


def _key_points(
    out: list[Change], base: str, before: list[KeyPoint], after: list[KeyPoint]
) -> None:
    def sig(kp: KeyPoint) -> tuple[str, str, bool]:
        return (kp.text, kp.type.value, kp.kc)

    _key_point_order(out, base, before, after)
    matcher = SequenceMatcher(a=[sig(k) for k in before], b=[sig(k) for k in after], autojunk=False)
    for op, i1, i2, j1, j2 in matcher.get_opcodes():
        if op == "equal":
            continue
        paired = min(i2 - i1, j2 - j1) if op == "replace" else 0
        for k in range(paired):
            old, new, j = before[i1 + k], after[j1 + k], j1 + k
            tags = _key_point_tags(old, new)
            _compare(out, f"{base}.key_points[{j}].text", old.text, new.text, tags)
            _compare(out, f"{base}.key_points[{j}].type", old.type.value, new.type.value, tags)
            _compare(out, f"{base}.key_points[{j}].kc", old.kc, new.kc, tags)
        for i in range(i1 + paired, i2):
            _whole_key_point(out, base, i, before[i], REMOVED)
        for j in range(j1 + paired, j2):
            _whole_key_point(out, base, j, after[j], ADDED)


def _check(out: list[Change], base: str, before: Check | None, after: Check | None) -> None:
    if before is None and after is None:
        return
    if before is None:
        _whole_check(out, base, after, ADDED)
    elif after is None:
        _whole_check(out, base, before, REMOVED)
    else:
        for name in ("characteristic", "gauge", "frequency", "reaction"):
            _compare(out, f"{base}.check.{name}", getattr(before, name), getattr(after, name))


def _images(out: list[Change], base: str, before: list[Image], after: list[Image]) -> None:
    """Pictures are matched by file: a new file is a removal plus an addition."""
    old = {i.src: i for i in before}
    new = {i.src: i for i in after}
    common_before = [k for k in old if k in new]
    common_after = [k for k in new if k in old]
    if common_before != common_after:
        out.append(Change(f"{base}.images", REORDERED, common_before, common_after))
    for src, image in old.items():
        if src not in new:
            _whole_image(out, base, image, REMOVED)
    for src, image in new.items():
        if src not in old:
            _whole_image(out, base, image, ADDED)
    for src in common_after:
        _compare(out, f"{base}.images[{src}].caption", old[src].caption, new[src].caption)


def _id_list(out: list[Change], base: str, name: str, before: list[str], after: list[str]) -> None:
    """A step's tools or gauges: each id is added, removed or kept; a new order is one change."""
    common_before = [k for k in before if k in after]
    common_after = [k for k in after if k in before]
    if common_before != common_after:
        out.append(Change(f"{base}.{name}", REORDERED, common_before, common_after))
    for tool_id in before:
        if tool_id not in after:
            _put(out, f"{base}.{name}[{tool_id}]", REMOVED, tool_id)
    for tool_id in after:
        if tool_id not in before:
            _put(out, f"{base}.{name}[{tool_id}]", ADDED, tool_id)


def _step_key(step: Step, by_id: bool) -> str:
    return step.id if by_id and step.id is not None else str(step.n)


def _steps(out: list[Change], base: Document, proposed: Document) -> None:
    by_id = base.uses_step_ids and proposed.uses_step_ids
    before = {_step_key(s, by_id): s for s in base.steps}
    after = {_step_key(s, by_id): s for s in proposed.steps}

    common_before = [k for k in before if k in after]
    common_after = [k for k in after if k in before]
    if common_before != common_after:
        out.append(Change("steps", REORDERED, common_before, common_after))

    for key in before:
        if key not in after:
            _whole_step(out, key, before[key], REMOVED)
    for key in after:
        if key not in before:
            _whole_step(out, key, after[key], ADDED)
    for key in common_after:
        old, new = before[key], after[key]
        path = f"steps[{key}]"
        _compare(out, f"{path}.n", old.n, new.n)
        if not by_id:
            _compare(out, f"{path}.id", old.id, new.id)
        _compare(out, f"{path}.what", old.what, new.what)
        _compare(out, f"{path}.why", old.why, new.why)
        for name in ("manual", "auto", "walk"):
            _compare(
                out, f"{path}.time_s.{name}", getattr(old.time_s, name), getattr(new.time_s, name)
            )
        _key_points(out, path, old.key_points, new.key_points)
        _check(out, path, old.check, new.check)
        _images(out, path, old.images, new.images)
        _id_list(out, path, "tools", old.tools, new.tools)
        _id_list(out, path, "gauges", old.gauges, new.gauges)


def _tools(out: list[Change], base: Document, proposed: Document) -> None:
    before = {t.id: t for t in base.tools}
    after = {t.id: t for t in proposed.tools}
    common_before = [k for k in before if k in after]
    common_after = [k for k in after if k in before]
    if common_before != common_after:
        out.append(Change("tools", REORDERED, common_before, common_after))
    for tool_id, tool in before.items():
        if tool_id not in after:
            tags = _tool_tags(tool)
            _put(out, f"tools[{tool_id}]", REMOVED, tool.model_dump(mode="json"), tags)
            _put(out, f"tools[{tool_id}].name", REMOVED, tool.name, tags)
            _put(out, f"tools[{tool_id}].gauge", REMOVED, tool.gauge, tags)
            if tool.image is not None:
                _put(out, f"tools[{tool_id}].image", REMOVED, tool.image)
    for tool_id, tool in after.items():
        if tool_id not in before:
            tags = _tool_tags(tool)
            _put(out, f"tools[{tool_id}]", ADDED, tool.model_dump(mode="json"), tags)
            _put(out, f"tools[{tool_id}].name", ADDED, tool.name, tags)
            _put(out, f"tools[{tool_id}].gauge", ADDED, tool.gauge, tags)
            if tool.image is not None:
                _put(out, f"tools[{tool_id}].image", ADDED, tool.image)
    for tool_id in common_after:
        old, new = before[tool_id], after[tool_id]
        tags = _tool_tags(old, new)
        _compare(out, f"tools[{tool_id}].name", old.name, new.name, tags)
        _compare(out, f"tools[{tool_id}].gauge", old.gauge, new.gauge, tags)
        _compare(out, f"tools[{tool_id}].image", old.image, new.image)


def _translation_value(tr: Translation) -> dict[str, Any]:
    return tr.model_dump(mode="json", exclude_none=True)


def _translations(out: list[Change], base: Document, proposed: Document) -> None:
    before, after = base.translations, proposed.translations
    for lang in sorted(set(before) | set(after)):
        path = f"translations[{lang}]"
        if lang not in after:
            _put(out, path, REMOVED, _translation_value(before[lang]))
            continue
        if lang not in before:
            _put(out, path, ADDED, _translation_value(after[lang]))
            continue
        old, new = before[lang], after[lang]
        _compare(out, f"{path}.title", old.title, new.title)
        _compare(out, f"{path}.hazards", old.hazards, new.hazards)
        _compare(out, f"{path}.ppe", old.ppe, new.ppe)
        _compare(out, f"{path}.tools", old.tools, new.tools)
        old_steps = {s.step: s for s in old.steps}
        new_steps = {s.step: s for s in new.steps}
        for key in sorted(set(old_steps) | set(new_steps)):
            step_path = f"{path}.steps[{key}]"
            if key not in new_steps:
                _put(
                    out,
                    step_path,
                    REMOVED,
                    old_steps[key].model_dump(mode="json", exclude_none=True),
                )
            elif key not in old_steps:
                _put(
                    out, step_path, ADDED, new_steps[key].model_dump(mode="json", exclude_none=True)
                )
            else:
                a, b = old_steps[key], new_steps[key]
                _compare(out, f"{step_path}.what", a.what, b.what)
                _compare(out, f"{step_path}.why", a.why, b.why)
                _compare(out, f"{step_path}.key_points", a.key_points, b.key_points)
                _compare(out, f"{step_path}.captions", a.captions, b.captions)


def _bom_pins(out: list[Change], before: dict[str, str], after: dict[str, str]) -> None:
    """The BOM revision a document pins for each of its parts: one path per part."""
    for part in before:
        if part not in after:
            _put(out, f"references.bom[{part}]", REMOVED, before[part])
    for part in after:
        if part not in before:
            _put(out, f"references.bom[{part}]", ADDED, after[part])
        else:
            _compare(out, f"references.bom[{part}]", before[part], after[part])


def diff(base: Document, proposed: Document) -> list[Change]:
    """Every field path that differs between two revisions of one document."""
    if base.doc_id != proposed.doc_id:
        raise ValueError(
            f"cannot compare {base.doc_id} with {proposed.doc_id}: different documents"
        )
    out: list[Change] = []
    for name in ("title", "area", "cell", "operation", "owner_role", "takt_s", "standard_wip"):
        _compare(out, name, getattr(base, name), getattr(proposed, name))
    for name in ("part_numbers", "ppe", "hazards"):
        _compare(out, name, getattr(base, name), getattr(proposed, name))
    for name in ("pfmea", "control_plan", "drawing"):
        _compare(
            out,
            f"references.{name}",
            getattr(base.references, name),
            getattr(proposed.references, name),
        )
    _bom_pins(out, base.references.bom, proposed.references.bom)
    _tools(out, base, proposed)
    _steps(out, base, proposed)
    _translations(out, base, proposed)
    return out
