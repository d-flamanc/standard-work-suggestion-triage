"""Time arithmetic shared by the renderer, the validator and the change analysis."""

from __future__ import annotations

from dataclasses import dataclass

from .models import Document, Step


def operator_time_s(step: Step) -> float:
    """Operator time for one step: manual plus walk. Machine (auto) time is not operator time."""
    return step.time_s.manual + step.time_s.walk


def cycle_time_s(doc: Document) -> float:
    """Operator cycle time: the sum of manual and walk time over every step."""
    return round(sum(operator_time_s(s) for s in doc.steps), 3)


def machine_time_s(doc: Document) -> float:
    return round(sum(s.time_s.auto for s in doc.steps), 3)


@dataclass(frozen=True)
class TaktCheck:
    cycle_time_s: float
    takt_s: float

    @property
    def exceeds(self) -> bool:
        return self.cycle_time_s > self.takt_s

    @property
    def margin_s(self) -> float:
        """Positive when the cycle fits inside takt, negative when it does not."""
        return round(self.takt_s - self.cycle_time_s, 3)


def takt_check(doc: Document) -> TaktCheck:
    return TaktCheck(cycle_time_s=cycle_time_s(doc), takt_s=doc.takt_s)
