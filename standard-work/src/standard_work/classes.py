"""Change classes and who must approve each one.

The order is the severity order from the change-control policy. ``ChangeClass`` is an ``IntEnum`` so
"the more severe of two classes" is ``max``, and nothing in the system can lower a class without
writing code that says so.
"""

from __future__ import annotations

from collections.abc import Iterable
from enum import IntEnum

from .roles import APPROVER_ROLES, AREA_LEAD, EHS, PROCESS_ENGINEER, QUALITY_ENGINEER


class ChangeClass(IntEnum):
    MINOR = 1
    PROCESS = 2
    QUALITY_CRITICAL = 3
    SAFETY = 4

    @property
    def label(self) -> str:
        return self.name.lower()

    @classmethod
    def parse(cls, value: str | ChangeClass) -> ChangeClass:
        if isinstance(value, cls):
            return value
        try:
            return cls[str(value).strip().upper().replace("-", "_").replace(" ", "_")]
        except KeyError:
            labels = ", ".join(c.label for c in cls)
            raise ValueError(f"unknown change class {value!r}; expected one of: {labels}") from None


ROLES_BY_CLASS: dict[ChangeClass, tuple[str, ...]] = {
    ChangeClass.MINOR: (AREA_LEAD,),
    ChangeClass.PROCESS: (PROCESS_ENGINEER,),
    ChangeClass.QUALITY_CRITICAL: (QUALITY_ENGINEER, PROCESS_ENGINEER),
    ChangeClass.SAFETY: (EHS, PROCESS_ENGINEER),
}

TRIAL_FROM = ChangeClass.PROCESS


def more_severe(*classes: ChangeClass | None) -> ChangeClass | None:
    present = [c for c in classes if c is not None]
    return max(present) if present else None


def roles_for(classes: Iterable[ChangeClass]) -> tuple[str, ...]:
    """The union of the approver roles of every class, in a fixed order."""
    needed = {role for c in classes for role in ROLES_BY_CLASS[c]}
    return tuple(role for role in APPROVER_ROLES if role in needed)


def trial_required(change_class: ChangeClass | None) -> bool:
    """A process change, and anything more severe, is trialed before release."""
    return change_class is not None and change_class >= TRIAL_FROM
