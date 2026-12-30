"""Urgent-safety keyword backstop.

A suggestion that describes a hazard happening now must page the area supervisor and EHS before
anything else. The model flags those, and this module checks the raw text for the same thing with
plain patterns, English and Spanish. The two are ORed: either one is enough, and nothing can switch
the backstop off. It is deliberately sensitive. A false alarm costs a phone call; a missed one
costs more.

Text is lower-cased and stripped of accents first, so ``Lesión`` and ``lesion`` are the same word.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

_EN_GUARD = (
    r"(?:guards?|guarding|interlocks?|light curtains?|e-?stops?|emergency stops?|"
    r"safety (?:switch(?:es)?|gates?|doors?|covers?))"
)
_EN_GUARD_STATE = (
    r"(?:missing|removed|gone|broken|bypassed|disabled|defeated|jammed|cracked|"
    r"(?:took|taken|left|come|came|fell|falls|falling|pulled|ripped) off|"
    r"not (?:working|in place|installed|attached)|no longer (?:there|working))"
)
_ES_GUARD = (
    r"(?:guardas?|resguardos?|enclavamientos?|cortinas? de luz|(?:paros?|paradas?) de emergencia)"
)
_ES_GUARD_STATE = (
    r"(?:faltante|faltan?|quitad[oa]s?|removid[oa]s?|retirad[oa]s?|rot[oa]s?|puentead[oa]s?|"
    r"anulad[oa]s?|deshabilitad[oa]s?|quit(?:o|aron)|retir(?:o|aron)|removi(?:o|eron)|"
    r"deshabilit(?:o|aron)|puente(?:o|aron)|sin)"
)
_GAP = r"(?:\W+\w+){0,3}?\W+"


@dataclass(frozen=True)
class Pattern:
    name: str
    language: str
    regex: str

    def search(self, normalized: str) -> re.Match[str] | None:
        return re.search(self.regex, normalized)


PATTERNS: tuple[Pattern, ...] = (
    Pattern(
        "injury",
        "en",
        r"\b(?:injur(?:y|ies|ed)|hurt|bleed(?:ing)?|bled|lacerat\w*|amputat\w*|unconscious|"
        r"passed out|fainted|ambulance|burned|burnt|electrocut\w*|electric(?:al)? shock|"
        r"got shocked)\b",
    ),
    Pattern("guard-missing", "en", rf"\b{_EN_GUARD}\b{_GAP}{_EN_GUARD_STATE}\b"),
    Pattern("guard-removed", "en", rf"\b{_EN_GUARD_STATE}\b{_GAP}{_EN_GUARD}\b"),
    Pattern("lockout", "en", r"\b(?:lock[ -]?out|loto|tag[ -]?out)\b"),
    Pattern("fire", "en", r"\b(?:fires?|flames?)\b"),
    Pattern("smoke", "en", r"\b(?:smok(?:e|ing|y)|smou?ldering)\b"),
    Pattern(
        "sparking",
        "en",
        r"\b(?:sparking|arcing|arc flash|sparks? (?:from|coming from|at) (?:the )?"
        r"(?:motor|panel|cable|wire|cord|plug|outlet|cabinet))\b",
    ),
    Pattern(
        "exposed-wiring",
        "en",
        r"\b(?:exposed|bare|frayed|live|stripped|damaged)\W+(?:\w+\W+){0,2}"
        r"(?:wir(?:e|es|ing)|cords?|cables?|conductors?)\b",
    ),
    Pattern(
        "gas-or-chemical",
        "en",
        r"\b(?:gas leak|leaking gas|chemical spill|acid spill|spilled (?:acid|chemical)|hazmat|"
        r"smell(?:s|ed|ing)? (?:like |of )?(?:gas|smoke|burn\w*)|burning smell)\b",
    ),
    Pattern(
        "lesion",
        "es",
        r"\b(?:lesion\w*|herid[oa]s?|me corte|se corto|sangr(?:e|ado|ando|a)|amput\w+|"
        r"inconsciente|desmay\w+|ambulancia|quemadur\w+|me queme|se quemo|electrocut\w+|"
        r"descarga electrica)\b",
    ),
    Pattern("guarda-estado", "es", rf"\b{_ES_GUARD}\b{_GAP}{_ES_GUARD_STATE}\b"),
    Pattern("estado-guarda", "es", rf"\b{_ES_GUARD_STATE}\b{_GAP}{_ES_GUARD}\b"),
    Pattern(
        "bloqueo",
        "es",
        r"\b(?:bloqueo (?:y|/) ?etiquetado|bloqueo/etiquetado|candado de bloqueo|loto)\b",
    ),
    Pattern("fuego", "es", r"\b(?:fuego|incendi\w+|en llamas)\b"),
    Pattern("humo", "es", r"\b(?:humo|humeando|echando humo)\b"),
    Pattern(
        "chispas",
        "es",
        r"\b(?:chisporrote\w*|cortocircuito|arco electrico|"
        r"chispas? (?:del|de la|en el|en la|desde) (?:motor|panel|cable|enchufe|tablero))\b",
    ),
    Pattern(
        "cables-expuestos",
        "es",
        r"\b(?:cables? (?:expuest[oa]s?|pelad[oa]s?|desnud[oa]s?|danad[oa]s?)|"
        r"cableado expuesto|alambres? expuest\w+)\b",
    ),
    Pattern(
        "gas-o-quimico",
        "es",
        r"\b(?:fuga de gas|escape de gas|derrame (?:quimico|de acido)|"
        r"huele a (?:gas|quemado|humo)|olor a (?:quemado|humo|gas))\b",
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
    language: str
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
            "hits": [
                {"pattern": h.pattern, "language": h.language, "matched": h.matched}
                for h in self.hits
            ],
        }


def keyword_hits(text: str) -> tuple[KeywordHit, ...]:
    normalized = normalize(text)
    hits = []
    for pattern in PATTERNS:
        match = pattern.search(normalized)
        if match:
            hits.append(KeywordHit(pattern.name, pattern.language, match.group(0)))
    return tuple(hits)


def urgent_safety(text: str, model_says_urgent: bool = False) -> UrgentDecision:
    """Urgent if the model says so or any pattern matches. The model cannot veto the patterns."""
    hits = keyword_hits(text)
    return UrgentDecision(
        urgent=model_says_urgent or bool(hits), by_model=model_says_urgent, hits=hits
    )
