"""A small, fully populated document used to exercise validation, rendering and change rules.

It is independent of the seed documents so editing seed data never changes what a rule test means.
Steps have ids; step S03 has a check, a key characteristic, a gauge and two pictures; two gauges
exist so a gauge swap is possible, and the BOM pin on EX-1001 gives the reference rules a target.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from standard_work.models import Document

BASE: dict[str, Any] = {
    "doc_id": "SW-TST-100",
    "title": "Press and check part",
    "area": "Finishing",
    "cell": "Cell 1",
    "operation": 40,
    "part_numbers": ["EX-1001"],
    "revision": "C",
    "status": "released",
    "effective": "2026-11-02",
    "owner_role": "process_engineer",
    "takt_s": 95,
    "standard_wip": 4,
    "ppe": ["safety glasses"],
    "hazards": ["pinch point at press"],
    "tools": [
        {"id": "FX-221", "name": "part carrier", "image": "img/tools/fx-221.jpg"},
        {"id": "TL-031", "name": "dispenser"},
        {"id": "GA-0457", "name": "optical flat", "gauge": True, "image": "img/tools/ga-0457.jpg"},
        {"id": "GA-0460", "name": "spare optical flat", "gauge": True},
    ],
    "references": {
        "pfmea": "PF-118",
        "control_plan": "CP-118",
        "drawing": "EX-1001",
        "bom": {"EX-1001": "B"},
    },
    "steps": [
        {
            "n": 1,
            "id": "S01",
            "what": "Load the part",
            "key_points": [
                {"text": "Seat the part against the stop", "type": "technique"},
                {"text": "Use the lift assist for heavy parts", "type": "ergonomic"},
            ],
            "why": "A part that is not seated is pressed crooked",
            "time_s": {"manual": 10, "auto": 0, "walk": 2},
            "tools": ["FX-221"],
        },
        {
            "n": 2,
            "id": "S02",
            "what": "Run the press cycle",
            "key_points": [
                {"text": "Keep hands clear of the ram", "type": "safety"},
                {"text": "Select the recipe on the traveler", "type": "technique"},
            ],
            "why": "The ram is a pinch point and the wrong recipe scraps the part",
            "time_s": {"manual": 5, "auto": 60, "walk": 0},
            "tools": ["TL-031"],
        },
        {
            "n": 3,
            "id": "S03",
            "what": "Check flatness",
            "key_points": [
                {"text": "No more than 2 light bands", "type": "quality", "kc": True},
                {"text": "Wipe the face first", "type": "technique"},
            ],
            "why": "Out-of-flat faces leak in the field",
            "time_s": {"manual": 18, "auto": 0, "walk": 3},
            "gauges": ["GA-0457"],
            "check": {
                "characteristic": "face flatness",
                "gauge": "GA-0457",
                "frequency": "every 5th part",
                "reaction": "Stop, quarantine back to last good check, call lead",
            },
            "images": [
                {"src": "img/s03-1.jpg", "caption": "Place the flat on the face"},
                {"src": "img/s03-2.jpg", "caption": "Count the light bands"},
            ],
        },
        {
            "n": 4,
            "id": "S04",
            "what": "Tag the part",
            "key_points": [{"text": "Tag shows the lot number", "type": "quality"}],
            "why": "Untagged parts lose traceability",
            "time_s": {"manual": 8, "auto": 0, "walk": 4},
        },
    ],
    "history": [
        {"rev": "A", "date": "2026-03-09", "change": "Initial release"},
        {"rev": "C", "date": "2026-11-02", "change": "Added hazard", "suggestion": "SW-2026-0098"},
    ],
    "translations": {
        "es": {
            "title": "Prensar e inspeccionar la pieza",
            "hazards": ["punto de atrapamiento en la prensa"],
            "ppe": ["lentes de seguridad"],
            "tools": {"FX-221": "portapieza"},
            "steps": [
                {
                    "step": "S01",
                    "what": "Cargar la pieza",
                    "key_points": [
                        "Asiente la pieza contra el tope",
                        "Use el asistente de elevación",
                    ],
                },
                {
                    "step": "S03",
                    "captions": ["Coloque el plano sobre la cara", "Cuente las bandas de luz"],
                },
            ],
        }
    },
}


def base_data(translations: bool = True) -> dict[str, Any]:
    data = deepcopy(BASE)
    if not translations:
        data["translations"] = {}
    return data


def base_doc(translations: bool = True) -> Document:
    return Document.model_validate(base_data(translations))
