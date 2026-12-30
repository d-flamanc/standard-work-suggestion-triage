"""The change-class rules, as a table.

Each rule names the field-path *shapes* it covers (a path with every ``[selector]`` replaced by
``[]``, so ``steps[S06].check.gauge`` has the shape ``steps[].check.gauge``) and the class they
carry. A change takes the class of the rule that matches its shape; the class of a whole edit is
the most severe class of any change in it (``classify``).

A few rules depend on what the content *is*, not where it sits: a key point is safety if its type
is safety, quality-critical if its type is quality or it is a key characteristic (kc), otherwise
process. Tags on the change say what is on either side of it, so turning a quality key point into
a technique one still counts as touching a quality key point.

Fail closed: a path no rule covers is quality-critical, never minor. A test walks every field of
the models and proves each is either covered by exactly one rule or deliberately ignored.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from .classes import ChangeClass, roles_for, trial_required
from .diff import TAG_GAUGE, TAG_KC, Change

_SELECTOR = re.compile(r"\[[^\]]*\]")

MINOR, PROCESS = ChangeClass.MINOR, ChangeClass.PROCESS
QUALITY, SAFETY = ChangeClass.QUALITY_CRITICAL, ChangeClass.SAFETY


def shape_of(path: str) -> str:
    return _SELECTOR.sub("[]", path)


def key_point_class(tags: tuple[str, ...]) -> ChangeClass:
    if "key_point:safety" in tags:
        return SAFETY
    if "key_point:quality" in tags or TAG_KC in tags:
        return QUALITY
    if "key_point:technique" in tags or "key_point:ergonomic" in tags:
        return PROCESS
    return SAFETY  # a key point of unknown type: assume the worst


def tool_class(tags: tuple[str, ...]) -> ChangeClass:
    return QUALITY if TAG_GAUGE in tags else PROCESS


@dataclass(frozen=True)
class Rule:
    name: str
    pattern: str
    change_class: ChangeClass | None
    touches: str
    by_tags: Callable[[tuple[str, ...]], ChangeClass] | None = None
    worst: ChangeClass | None = None  # class a bare path takes when the content decides the class

    def matches(self, shape: str) -> bool:
        return re.fullmatch(self.pattern, shape) is not None

    def class_for(self, change: Change | str) -> ChangeClass:
        if self.by_tags is None:
            assert self.change_class is not None
            return self.change_class
        if isinstance(change, str):
            assert self.worst is not None
            return self.worst
        return self.by_tags(change.tags)


RULES: tuple[Rule, ...] = (
    Rule(
        "wording",
        r"title|steps\[\]\.(what|why)",
        MINOR,
        "title; a step's what or why",
    ),
    Rule(
        "images",
        r"steps\[\]\.images(\[\](\.(src|caption))?)?|tools\[\]\.image",
        MINOR,
        "a step's pictures or a tool's photo: adding, removing, reordering, replacing, captioning",
    ),
    Rule(
        "steps",
        r"steps|steps\[\]|steps\[\]\.(n|id)",
        PROCESS,
        "adding, removing or reordering steps (and their numbers)",
    ),
    Rule("time", r"steps\[\]\.time_s\.(manual|auto|walk)", PROCESS, "time_s (manual, auto, walk)"),
    Rule(
        "line",
        r"standard_wip|takt_s|area|cell|operation|owner_role",
        PROCESS,
        "standard_wip, takt_s, and where the document applies (area, cell, operation, owner_role)",
    ),
    Rule("tool-order", r"tools", PROCESS, "reordering tools"),
    Rule(
        "tool",
        r"tools\[\](\.(id|name|gauge))?",
        None,
        "adding, removing or changing a tool: quality_critical if it is a gauge, else process",
        by_tags=tool_class,
        worst=QUALITY,
    ),
    Rule(
        "step-tools",
        r"steps\[\]\.tools(\[\])?",
        PROCESS,
        "adding, removing or reordering the tools a step uses",
    ),
    Rule(
        "step-gauges",
        r"steps\[\]\.gauges\[\]",
        QUALITY,
        "adding or removing a gauge a step uses",
    ),
    Rule("step-gauge-order", r"steps\[\]\.gauges", PROCESS, "reordering the gauges a step uses"),
    Rule(
        "key-point",
        r"steps\[\]\.key_points(\[\](\.(text|type|kc))?)?",
        None,
        "adding, removing, editing or reordering a key point: safety if type safety, "
        "quality_critical if type quality or kc, else process (technique, ergonomic)",
        by_tags=key_point_class,
        worst=SAFETY,
    ),
    Rule(
        "check",
        r"steps\[\]\.check(\.(characteristic|gauge|frequency|reaction))?",
        QUALITY,
        "any check field",
    ),
    Rule(
        "references",
        r"references\.(pfmea|control_plan|drawing|bom)|steps\[\]\.reference",
        QUALITY,
        "references (PFMEA, control plan, drawing, bill of materials), and a step's reference",
    ),
    Rule("part-numbers", r"part_numbers", QUALITY, "part_numbers"),
    Rule(
        "hazards-ppe",
        r"hazards\.(high_energy(\[\](\.(hazard|category))?)?|low_energy)|ppe|steps\[\]\.ppe",
        SAFETY,
        "hazards (high energy and low energy), ppe, a step's extra ppe",
    ),
)

# Fields an edit does not own. doc_id must match (diff raises otherwise); the rest are set by the
# workflow when a revision is released.
IGNORED: tuple[re.Pattern[str], ...] = tuple(
    re.compile(p)
    for p in (r"doc_id", r"revision", r"status", r"effective", r"history(\[\].*|\..*)?")
)


def rule_for(shape: str) -> Rule | None:
    for rule in RULES:
        if rule.matches(shape):
            return rule
    return None


def is_ignored(shape: str) -> bool:
    return any(p.fullmatch(shape) for p in IGNORED)


def rules_table() -> str:
    """The rule table as Markdown. The policy document embeds it and a test keeps them equal."""
    lines = ["| Rule | Class | Covers |", "|---|---|---|"]
    for rule in RULES:
        label = rule.change_class.label if rule.change_class else "by content"
        lines.append(f"| `{rule.name}` | {label} | {rule.touches} |")
    return "\n".join(lines)


def classify_change(change: Change | str) -> ChangeClass:
    """The class of one touched field. A bare path carries no content tags, so a content-driven rule
    (key point, tool) takes the most severe class it can; an unmatched path is quality-critical."""
    path = change if isinstance(change, str) else change.path
    rule = rule_for(shape_of(path))
    return QUALITY if rule is None else rule.class_for(change)


@dataclass(frozen=True)
class Classification:
    change_class: ChangeClass | None
    touched: tuple[ChangeClass, ...]
    paths_by_class: dict[ChangeClass, tuple[str, ...]]
    roles: tuple[str, ...]
    trial_required: bool

    def to_dict(self) -> dict[str, object]:
        return {
            "class": self.change_class.label if self.change_class else None,
            "touched_classes": [c.label for c in self.touched],
            "paths_by_class": {c.label: list(p) for c, p in self.paths_by_class.items()},
            "required_roles": list(self.roles),
            "trial_required": self.trial_required,
        }


def classify(changes: Iterable[Change | str]) -> Classification:
    """The class of an edit is the most severe class it touches; the required approver roles are the
    union over every class it touches. No changes means no class and no approvers."""
    by_class: dict[ChangeClass, list[str]] = {}
    for change in changes:
        path = change if isinstance(change, str) else change.path
        by_class.setdefault(classify_change(change), []).append(path)
    touched = tuple(sorted(by_class))
    top = touched[-1] if touched else None
    return Classification(
        change_class=top,
        touched=touched,
        paths_by_class={c: tuple(by_class[c]) for c in touched},
        roles=roles_for(touched),
        trial_required=trial_required(top),
    )
