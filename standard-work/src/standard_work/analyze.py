"""The full change analysis: what a proposed revision touches, how severe it is, who approves it.

``analyze`` is the one entry point the rest of the system uses. It is pure code over two documents
and an optional class the model proposed. Nothing here calls a model, and nothing in it can be
steered by text a model wrote.

Final class = the more severe of the model's class and the code's class. Code never lowers a class,
and ``raised_by_code`` records when it raised one (a key metric: it counts the model's
under-classifications that code caught).

Cycle time is the sum of manual and walk time per step, before and after, with a warning when the
proposed cycle exceeds the proposed takt.

References to update: the control plan and the PFMEA, whenever a check or a key characteristic
(a key point with kc) is touched.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .classes import ChangeClass, more_severe, roles_for, trial_required
from .diff import TAG_KC, Change, diff
from .metrics import cycle_time_s
from .models import Document
from .rules import classify, shape_of


@dataclass(frozen=True)
class ReferenceUpdate:
    kind: str  # "control_plan" | "pfmea"
    reference: str | None  # the document ID on file, if the document names one
    because: tuple[str, ...]  # the touched paths that make it necessary

    def to_dict(self) -> dict[str, Any]:
        return {"kind": self.kind, "reference": self.reference, "because": list(self.because)}


def references_to_update(base: Document, changes: list[Change]) -> tuple[ReferenceUpdate, ...]:
    """Control plan and PFMEA, whenever a check or a key characteristic is touched."""
    because = tuple(
        c.path for c in changes if shape_of(c.path).startswith("steps[].check") or TAG_KC in c.tags
    )
    if not because:
        return ()
    return (
        ReferenceUpdate("control_plan", base.references.control_plan, because),
        ReferenceUpdate("pfmea", base.references.pfmea, because),
    )


@dataclass(frozen=True)
class Analysis:
    doc_id: str
    base_revision: str
    changes: tuple[Change, ...]
    code_class: ChangeClass | None
    model_class: ChangeClass | None
    final_class: ChangeClass | None
    raised_by_code: bool
    touched_classes: tuple[ChangeClass, ...]
    roles: tuple[str, ...]
    trial_required: bool
    cycle_before_s: float
    cycle_after_s: float
    takt_before_s: float
    takt_after_s: float
    references: tuple[ReferenceUpdate, ...]

    @property
    def takt_exceeded(self) -> bool:
        return self.cycle_after_s > self.takt_after_s

    @property
    def takt_warning(self) -> str | None:
        if not self.takt_exceeded:
            return None
        return (
            f"Operator cycle time {self.cycle_after_s:g} s exceeds takt {self.takt_after_s:g} s "
            f"(was {self.cycle_before_s:g} s against takt {self.takt_before_s:g} s)"
        )

    @property
    def paths(self) -> list[str]:
        return [c.path for c in self.changes]

    def to_dict(self) -> dict[str, Any]:
        def label(c: ChangeClass | None) -> str | None:
            return c.label if c else None

        return {
            "doc_id": self.doc_id,
            "base_revision": self.base_revision,
            "model_class": label(self.model_class),
            "code_class": label(self.code_class),
            "final_class": label(self.final_class),
            "raised_by_code": self.raised_by_code,
            "touched_classes": [c.label for c in self.touched_classes],
            "required_roles": list(self.roles),
            "trial_required": self.trial_required,
            "cycle_time_s": {"before": self.cycle_before_s, "after": self.cycle_after_s},
            "takt_s": {"before": self.takt_before_s, "after": self.takt_after_s},
            "takt_warning": self.takt_warning,
            "references_to_update": [r.to_dict() for r in self.references],
            "changes": [c.to_dict() for c in self.changes],
        }


def analyze(
    base: Document,
    proposed: Document,
    model_class: ChangeClass | str | None = None,
) -> Analysis:
    """Diff, classify and size a proposed revision.

    ``model_class`` is what the model said; it can raise nothing and lower nothing. The final class
    is the more severe of the two, and the approver roles are the union over every class the edit
    touches plus the roles of the final class, so a model that over-classifies still gets the extra
    review.
    """
    changes = diff(base, proposed)
    code = classify(changes)
    model = ChangeClass.parse(model_class) if model_class is not None else None
    final = more_severe(model, code.change_class)
    raised = model is not None and code.change_class is not None and code.change_class > model
    classes = set(code.touched)
    if final is not None:
        classes.add(final)
    return Analysis(
        doc_id=base.doc_id,
        base_revision=base.revision,
        changes=tuple(changes),
        code_class=code.change_class,
        model_class=model,
        final_class=final,
        raised_by_code=raised,
        touched_classes=code.touched,
        roles=roles_for(classes),
        trial_required=trial_required(final),
        cycle_before_s=cycle_time_s(base),
        cycle_after_s=cycle_time_s(proposed),
        takt_before_s=base.takt_s,
        takt_after_s=proposed.takt_s,
        references=references_to_update(base, changes),
    )
