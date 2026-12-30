"""Urgent-safety keyword backstop.

A suggestion that describes a hazard happening now must page the area supervisor and EHS before
anything else. The model flags those, and this module checks the raw text for the same thing with
plain patterns. The two are ORed: either one is enough, and nothing can switch the backstop off. It
is deliberately sensitive. A false alarm costs a phone call; a missed one costs more.

Text is lower-cased and stripped of accents first, so ``Pérez`` and ``perez`` are the same word.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

_GUARD = (
    r"(?:guards?|guarding|interlocks?|light curtains?|e-?stops?|emergency stops?|"
    r"safety (?:switch(?:es)?|gates?|doors?|covers?))"
)
_GUARD_STATE = (
    r"(?:missing|removed|gone|broken|bypassed|disabled|defeated|jammed|cracked|damaged|loose|"
    r"propped open|wired open|taped over|"
    r"(?:took|taken|left|come|came|fell|falls|falling|pulled|ripped) off|"
    r"(?:(?:is|was|are|were)n['’]t|not) (?:working|in place|installed|attached)|"
    r"no longer (?:there|working))"
)
_ABSENT = r"(?:no|without|lacks?|lacking)"
_DETERMINER = r"(?:a|an|the|any|working|proper|safety|protective|functional)"
# Up to ten words between a device and its state, never across a sentence break. A guard named in
# one sentence and something "missing" in the next is not the same report.
_GAP = r"(?:[^\w.!?;]+\w+){0,10}?[^\w.!?;]+"
_PERSON = r"(?:his|her|their|my|our|a|an)"
_BODY = (
    r"(?:fingers?|hands?|thumbs?|wrists?|arms?|legs?|foot|feet|toes?|eyes?|knees?|ankles?|"
    r"shoulders?)"
)
_CHEMICAL = r"(?:gas|chemicals?|acid|solvent)"


@dataclass(frozen=True)
class Pattern:
    name: str
    regex: str

    def search(self, normalized: str) -> re.Match[str] | None:
        return re.search(self.regex, normalized)


PATTERNS: tuple[Pattern, ...] = (
    Pattern(
        "injury",
        r"\b(?:injur(?:y|ies|ed)|hurt|bleed(?:ing)?|bled|lacerat\w*|amputat\w*|unconscious|"
        r"passed out|fainted|ambulance|burned|burnt|scalded|electrocut\w*)\b",
    ),
    Pattern(
        "injury-body",
        rf"\b(?:cut|sliced|gashed|crushed|pinched|smashed|sprained|fractured|broke)\W+{_PERSON}\W+"
        rf"(?:\w+\W+)?{_BODY}\b",
    ),
    Pattern(
        "electric-shock",
        r"\b(?:(?:got|get|gets|getting|was|were|been|being)\W+(?:\w+\W+)?shocked|"
        r"shocked\W+(?:by|from)|electric(?:al)?\W+shock)\b",
    ),
    Pattern(
        "caught-in",
        r"\b(?:(?:hands?|fingers?|arms?|sleeves?|gloves?|hair|clothing|foot|feet|legs?)\W+"
        r"(?:\w+\W+){0,3}?(?:caught|trapped|pinned|crushed|pulled\W+into|dragged\W+into)|"
        r"(?:caught|trapped|pinned)\W+(?:(?:his|her|their|my|our|a|an|the)\W+)?"
        r"(?:hands?|fingers?|arms?|sleeves?|gloves?|hair|clothing))\b",
    ),
    Pattern("guard-missing", rf"\b{_GUARD}\b{_GAP}{_GUARD_STATE}\b"),
    Pattern("guard-removed", rf"\b{_GUARD_STATE}\b{_GAP}{_GUARD}\b"),
    Pattern(
        "guard-absent",
        rf"\b{_ABSENT}\W+(?:{_DETERMINER}\W+){{0,2}}{_GUARD}\b",
    ),
    Pattern("lockout", r"\b(?:lock[ -]?out|loto|tag[ -]?out)\b"),
    Pattern("fire", r"\b(?:fires?|flames?)\b"),
    Pattern("smoke", r"\b(?:smok(?:e|ing|y)|smou?ldering)\b"),
    Pattern(
        "sparking",
        r"\b(?:sparking|arcing|arc flash|sparks? (?:from|coming from|at) (?:the )?"
        r"(?:motor|panel|cable|wire|cord|plug|outlet|cabinet))\b",
    ),
    Pattern(
        "exposed-wiring",
        r"\b(?:exposed|bare|frayed|live|stripped|damaged)\W+(?:\w+\W+){0,2}"
        r"(?:wir(?:e|es|ing)|cords?|cables?|conductors?)\b",
    ),
    Pattern(
        "gas-or-chemical",
        rf"\b(?:{_CHEMICAL}\W+(?:(?:is|are|was|were)\W+)?(?:leak|spill)(?:s|ed|ing)?|"
        rf"(?:leak|spill)(?:s|ed|ing)?\W+(?:(?:of|from)\W+)?{_CHEMICAL}|hazmat|"
        r"smell(?:s|ed|ing)? (?:like |of )?(?:gas|smoke|burn\w*)|burning smell)\b",
    ),
)


def normalize(text: str) -> str:
    """Lower-case, drop accents and collapse whitespace, so patterns match however it was typed."""
    decomposed = unicodedata.normalize("NFKD", text)
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", stripped.casefold())


@dataclass(frozen=True)
class KeywordHit:
    pattern: str
    matched: str


@dataclass(frozen=True)
class UrgentDecision:
    urgent: bool
    by_model: bool
    hits: tuple[KeywordHit, ...]

    @property
    def by_keywords(self) -> bool:
        return bool(self.hits)

    def to_dict(self) -> dict[str, object]:
        return {
            "urgent": self.urgent,
            "by_model": self.by_model,
            "by_keywords": self.by_keywords,
            "hits": [{"pattern": h.pattern, "matched": h.matched} for h in self.hits],
        }


def keyword_hits(text: str) -> tuple[KeywordHit, ...]:
    normalized = normalize(text)
    hits = []
    for pattern in PATTERNS:
        match = pattern.search(normalized)
        if match:
            hits.append(KeywordHit(pattern.name, match.group(0)))
    return tuple(hits)


def urgent_safety(text: str, model_says_urgent: bool = False) -> UrgentDecision:
    """Urgent if the model says so or any pattern matches. The model cannot veto the patterns."""
    hits = keyword_hits(text)
    return UrgentDecision(
        urgent=model_says_urgent or bool(hits), by_model=model_says_urgent, hits=hits
    )
