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
    r"(?:missing|removed|gone|broken|bypassed|disabled|defeated|jammed|cracked|damaged|loose|"
    r"propped open|wired open|taped over|"
    r"(?:took|taken|left|come|came|fell|falls|falling|pulled|ripped) off|"
    r"(?:(?:is|was|are|were)n['’]t|not) (?:working|in place|installed|attached)|"
    r"no longer (?:there|working))"
)
_EN_ABSENT = r"(?:no|without|lacks?|lacking)"
_ES_GUARD = (
    r"(?:guardas?|resguardos?|enclavamientos?|cortinas? de luz|(?:paros?|paradas?) de emergencia)"
)
_ES_GUARD_STATE = (
    r"(?:faltante|faltan?|quitad[oa]s?|removid[oa]s?|retirad[oa]s?|rot[oa]s?|puentead[oa]s?|"
    r"anulad[oa]s?|deshabilitad[oa]s?|quit(?:o|aron)|retir(?:o|aron)|removi(?:o|eron)|"
    r"deshabilit(?:o|aron)|puente(?:o|aron))"
)
_ES_ABSENT = r"(?:sin|no (?:tiene|tienen|hay|existe|existen|cuenta con|cuentan con))"
_DETERMINER = r"(?:a|an|the|any|working|proper|safety|protective|functional)"
_ES_DETERMINER = r"(?:la|las|el|los|una|un|ninguna|ningun)"
# Up to ten words between a device and its state, never across a sentence break. A guard named in
# one sentence and something "missing" in the next is not the same report.
_GAP = r"(?:[^\w.!?;]+\w+){0,10}?[^\w.!?;]+"
_PERSON = r"(?:his|her|their|my|our|a|an)"
_BODY = (
    r"(?:fingers?|hands?|thumbs?|wrists?|arms?|legs?|foot|feet|toes?|eyes?|knees?|ankles?|"
    r"shoulders?)"
)
_ES_BODY = r"(?:mano|manos|dedos?|brazo|manga|guante|pierna|pie|cabello|pelo)"
_CHEMICAL = r"(?:gas|chemicals?|acid|solvent)"
_ES_CHEMICAL = r"(?:gas|quimic[oa]s?|acidos?)"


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
        r"passed out|fainted|ambulance|burned|burnt|scalded|electrocut\w*)\b",
    ),
    Pattern(
        "injury-body",
        "en",
        rf"\b(?:cut|sliced|gashed|crushed|pinched|smashed|sprained|fractured|broke)\W+{_PERSON}\W+"
        rf"(?:\w+\W+)?{_BODY}\b",
    ),
    Pattern(
        "electric-shock",
        "en",
        r"\b(?:(?:got|get|gets|getting|was|were|been|being)\W+(?:\w+\W+)?shocked|"
        r"shocked\W+(?:by|from)|electric(?:al)?\W+shock)\b",
    ),
    Pattern(
        "caught-in",
        "en",
        r"\b(?:(?:hands?|fingers?|arms?|sleeves?|gloves?|hair|clothing|foot|feet|legs?)\W+"
        r"(?:\w+\W+){0,3}?(?:caught|trapped|pinned|crushed|pulled\W+into|dragged\W+into)|"
        r"(?:caught|trapped|pinned)\W+(?:(?:his|her|their|my|our|a|an|the)\W+)?"
        r"(?:hands?|fingers?|arms?|sleeves?|gloves?|hair|clothing))\b",
    ),
    Pattern("guard-missing", "en", rf"\b{_EN_GUARD}\b{_GAP}{_EN_GUARD_STATE}\b"),
    Pattern("guard-removed", "en", rf"\b{_EN_GUARD_STATE}\b{_GAP}{_EN_GUARD}\b"),
    Pattern(
        "guard-absent",
        "en",
        rf"\b{_EN_ABSENT}\W+(?:{_DETERMINER}\W+){{0,2}}{_EN_GUARD}\b",
    ),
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
        rf"\b(?:{_CHEMICAL}\W+(?:(?:is|are|was|were)\W+)?(?:leak|spill)(?:s|ed|ing)?|"
        rf"(?:leak|spill)(?:s|ed|ing)?\W+(?:(?:of|from)\W+)?{_CHEMICAL}|hazmat|"
        r"smell(?:s|ed|ing)? (?:like |of )?(?:gas|smoke|burn\w*)|burning smell)\b",
    ),
    Pattern(
        "lesion",
        "es",
        r"\b(?:lesion\w*|lastim\w+|fractur\w+|machuc\w+|herid[oa]s?|me corte|se corto|"
        r"sangr(?:e|ado|ando|a)|amput\w+|inconsciente|desmay\w+|ambulancia|quemadur\w+|"
        r"me queme|se quemo|electrocut\w+|descarga electrica)\b",
    ),
    Pattern(
        "atrapado",
        "es",
        rf"\b(?:atrap(?:o|ado|ada|aron|e)\W+(?:(?:la|el|mi|su|me|las|los)\W+)?{_ES_BODY}|"
        rf"{_ES_BODY}\W+(?:\w+\W+){{0,3}}?atrap(?:ad[oa]s?|o|aron))\b",
    ),
    Pattern("guarda-estado", "es", rf"\b{_ES_GUARD}\b{_GAP}{_ES_GUARD_STATE}\b"),
    Pattern("estado-guarda", "es", rf"\b{_ES_GUARD_STATE}\b{_GAP}{_ES_GUARD}\b"),
    Pattern(
        "guarda-ausente",
        "es",
        rf"\b{_ES_ABSENT}\W+(?:{_ES_DETERMINER}\W+){{0,2}}{_ES_GUARD}\b",
    ),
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
        rf"\b(?:(?:fuga|derrame|escape)s?\W+(?:de\W+)?{_ES_CHEMICAL}|"
        rf"{_ES_CHEMICAL}\W+(?:\w+\W+)?(?:derramad[oa]s?|fugando|escapando)|"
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
