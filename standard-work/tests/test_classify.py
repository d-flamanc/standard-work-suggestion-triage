"""Change classification: one table row per rule, plus the properties that must always hold.

Each case edits a small base document (tests/builders.py), then checks the class, the approver
roles, whether a trial is required, and that the paths a reviewer must see are among those
reported.
"""

from __future__ import annotations

from collections.abc import Callable
from copy import deepcopy
from dataclasses import dataclass
from typing import Any, get_args, get_origin

import pytest
from pydantic import BaseModel

from standard_work.analyze import analyze
from standard_work.classes import ChangeClass, more_severe, roles_for
from standard_work.diff import diff, paths
from standard_work.models import Document
from standard_work.roles import AREA_LEAD as AL
from standard_work.roles import EHS
from standard_work.roles import PROCESS_ENGINEER as PE
from standard_work.roles import QUALITY_ENGINEER as QE
from standard_work.rules import (
    IGNORED,
    RULES,
    classify,
    classify_change,
    is_ignored,
    rule_for,
    shape_of,
)
from tests.builders import base_data, base_doc

MINOR, PROCESS = ChangeClass.MINOR, ChangeClass.PROCESS
QUALITY, SAFETY = ChangeClass.QUALITY_CRITICAL, ChangeClass.SAFETY

Mutation = Callable[[dict[str, Any]], None]


def step(d: dict[str, Any], key: str) -> dict[str, Any]:
    return next(s for s in d["steps"] if s["id"] == key)


NEW_STEP: dict[str, Any] = {
    "n": 5,
    "id": "S05",
    "what": "Clean the fixture",
    "key_points": [{"text": "Wipe the stop with a dry cloth", "type": "technique"}],
    "why": "Debris seats parts crooked",
    "time_s": {"manual": 6, "walk": 1},
}


def add_step(d: dict[str, Any]) -> None:
    d["steps"].append(deepcopy(NEW_STEP))


def add_step_with_check(d: dict[str, Any]) -> None:
    new = deepcopy(NEW_STEP)
    new["check"] = {
        "characteristic": "fixture clean",
        "gauge": "GA-0457",
        "frequency": "every part",
        "reaction": "Clean again",
    }
    d["steps"].append(new)


def reorder_steps(d: dict[str, Any]) -> None:
    steps = d["steps"]
    steps[1], steps[2] = steps[2], steps[1]
    for position, s in enumerate(steps, start=1):
        s["n"] = position


def swap_tools(d: dict[str, Any]) -> None:
    d["tools"][0], d["tools"][1] = d["tools"][1], d["tools"][0]


def swap_key_points(key: str, i: int, j: int) -> Mutation:
    def mutate(d: dict[str, Any]) -> None:
        kps = step(d, key)["key_points"]
        kps[i], kps[j] = kps[j], kps[i]

    return mutate


def remove_step(key: str) -> Mutation:
    return lambda d: d.update(steps=[s for s in d["steps"] if s["id"] != key])


def remove_tool(tool_id: str) -> Mutation:
    def mutate(d: dict[str, Any]) -> None:
        d["tools"] = [t for t in d["tools"] if t["id"] != tool_id]
        for s in d["steps"]:
            s["tools"] = [t for t in s.get("tools", []) if t != tool_id]
            s["gauges"] = [g for g in s.get("gauges", []) if g != tool_id]

    return mutate


def make_gauge(tool_id: str) -> Mutation:
    """Turn a step tool into a gauge, as a reviewer would have to when relabeling it."""

    def mutate(d: dict[str, Any]) -> None:
        next(t for t in d["tools"] if t["id"] == tool_id)["gauge"] = True
        for s in d["steps"]:
            if tool_id in s.get("tools", []):
                s["tools"].remove(tool_id)
                s["gauges"] = [*s.get("gauges", []), tool_id]

    return mutate


def two_step_tools(d: dict[str, Any]) -> None:
    step(d, "S01")["tools"] = ["FX-221", "TL-031"]


def two_step_gauges(d: dict[str, Any]) -> None:
    step(d, "S03")["gauges"] = ["GA-0457", "GA-0460"]


def add_step_with(**extra: Any) -> Mutation:
    return lambda d: d["steps"].append({**deepcopy(NEW_STEP), **extra})


def remove_check(d: dict[str, Any]) -> None:
    del step(d, "S03")["check"]


def add_check(d: dict[str, Any]) -> None:
    step(d, "S01")["check"] = {
        "characteristic": "seated",
        "gauge": None,
        "frequency": "every part",
        "reaction": "Reseat",
    }


@dataclass(frozen=True)
class Case:
    name: str
    mutate: Mutation
    change_class: ChangeClass
    roles: tuple[str, ...]
    includes: tuple[str, ...] = ()
    translations: bool = False
    setup: Mutation | None = None

    @property
    def trial(self) -> bool:
        return self.change_class >= PROCESS


CASES: tuple[Case, ...] = (
    # --- minor: wording of what/why, image, title, a translation -------------------------------
    Case(
        "title reworded",
        lambda d: d.update(title="Press and inspect part"),
        MINOR,
        (AL,),
        ("title",),
    ),
    Case(
        "step what reworded",
        lambda d: step(d, "S01").update(what="Place the part"),
        MINOR,
        (AL,),
        ("steps[S01].what",),
    ),
    Case(
        "step why reworded",
        lambda d: step(d, "S02").update(why="Hands near the ram get pinched"),
        MINOR,
        (AL,),
        ("steps[S02].why",),
    ),
    Case(
        "step picture replaced",
        lambda d: step(d, "S03")["images"][0].update(src="img/s03-new.jpg"),
        MINOR,
        (AL,),
        ("steps[S03].images[img/s03-1.jpg]", "steps[S03].images[img/s03-new.jpg]"),
    ),
    Case(
        "step picture caption reworded",
        lambda d: step(d, "S03")["images"][0].update(caption="Seat the flat on the face"),
        MINOR,
        (AL,),
        ("steps[S03].images[img/s03-1.jpg].caption",),
    ),
    Case(
        "step picture added",
        lambda d: step(d, "S01").update(images=[{"src": "img/s01-1.jpg", "caption": "Seat it"}]),
        MINOR,
        (AL,),
        ("steps[S01].images[img/s01-1.jpg]",),
    ),
    Case(
        "step picture removed",
        lambda d: step(d, "S03")["images"].pop(),
        MINOR,
        (AL,),
        ("steps[S03].images[img/s03-2.jpg]",),
    ),
    Case(
        "step pictures reordered",
        lambda d: step(d, "S03")["images"].reverse(),
        MINOR,
        (AL,),
        ("steps[S03].images",),
    ),
    Case(
        "tool photo added",
        lambda d: d["tools"][1].update(image="img/tools/tl-031.jpg"),
        MINOR,
        (AL,),
        ("tools[TL-031].image",),
    ),
    Case(
        "tool photo replaced",
        lambda d: d["tools"][0].update(image="img/tools/fx-221-b.jpg"),
        MINOR,
        (AL,),
        ("tools[FX-221].image",),
    ),
    Case(
        "gauge photo removed",
        lambda d: d["tools"][2].pop("image"),
        MINOR,
        (AL,),
        ("tools[GA-0457].image",),
    ),
    Case(
        "translation title only",
        lambda d: d["translations"]["es"].update(title="Prensar la pieza"),
        MINOR,
        (AL,),
        ("translations[es].title",),
        translations=True,
    ),
    Case(
        "translation step wording",
        lambda d: d["translations"]["es"]["steps"][0].update(what="Poner la pieza"),
        MINOR,
        (AL,),
        ("translations[es].steps[S01].what",),
        translations=True,
    ),
    Case(
        "translation key points",
        lambda d: d["translations"]["es"]["steps"][0]["key_points"].__setitem__(
            0, "Asiente la pieza"
        ),
        MINOR,
        (AL,),
        ("translations[es].steps[S01].key_points",),
        translations=True,
    ),
    Case(
        "translation hazards",
        lambda d: d["translations"]["es"].update(hazards=["atrapamiento en la prensa"]),
        MINOR,
        (AL,),
        ("translations[es].hazards",),
        translations=True,
    ),
    Case(
        "translation tool name",
        lambda d: d["translations"]["es"]["tools"].update({"FX-221": "soporte"}),
        MINOR,
        (AL,),
        ("translations[es].tools",),
        translations=True,
    ),
    Case(
        "translation picture captions",
        lambda d: next(s for s in d["translations"]["es"]["steps"] if s["step"] == "S03").update(
            captions=["Ponga el plano", "Cuente las bandas"]
        ),
        MINOR,
        (AL,),
        ("translations[es].steps[S03].captions",),
        translations=True,
    ),
    Case(
        "translation added",
        lambda d: d["translations"].update(fr={"title": "Presser la pièce"}),
        MINOR,
        (AL,),
        ("translations[fr]",),
        translations=True,
    ),
    Case(
        "translation removed",
        lambda d: d.update(translations={}),
        MINOR,
        (AL,),
        ("translations[es]",),
        translations=True,
    ),
    # --- process: steps, time, non-gauge tools, WIP, takt, technique/ergonomic key points ------
    Case(
        "steps reordered", reorder_steps, PROCESS, (PE,), ("steps", "steps[S02].n", "steps[S03].n")
    ),
    Case("step added", add_step, PROCESS, (AL, PE), ("steps[S05]", "steps[S05].time_s.manual")),
    Case("step removed", remove_step("S01"), PROCESS, (AL, PE), ("steps[S01]", "steps[S01].why")),
    Case(
        "time_s changed",
        lambda d: step(d, "S04")["time_s"].update(manual=11),
        PROCESS,
        (PE,),
        ("steps[S04].time_s.manual",),
    ),
    Case(
        "machine time changed",
        lambda d: step(d, "S02")["time_s"].update(auto=75),
        PROCESS,
        (PE,),
        ("steps[S02].time_s.auto",),
    ),
    Case(
        "walk time changed",
        lambda d: step(d, "S01")["time_s"].update(walk=5),
        PROCESS,
        (PE,),
        ("steps[S01].time_s.walk",),
    ),
    Case(
        "non-gauge tool added",
        lambda d: d["tools"].append({"id": "TL-050", "name": "brush"}),
        PROCESS,
        (PE,),
        ("tools[TL-050]",),
    ),
    Case(
        "non-gauge tool removed",
        remove_tool("TL-031"),
        PROCESS,
        (PE,),
        ("tools[TL-031]", "steps[S02].tools[TL-031]"),
    ),
    Case(
        "non-gauge tool renamed",
        lambda d: d["tools"][0].update(name="part holder"),
        PROCESS,
        (PE,),
        ("tools[FX-221].name",),
    ),
    Case("tools reordered", swap_tools, PROCESS, (PE,), ("tools",)),
    Case(
        "step tool added",
        lambda d: step(d, "S01").update(tools=["FX-221", "TL-031"]),
        PROCESS,
        (PE,),
        ("steps[S01].tools[TL-031]",),
    ),
    Case(
        "step tool removed",
        lambda d: step(d, "S01").update(tools=[]),
        PROCESS,
        (PE,),
        ("steps[S01].tools[FX-221]",),
    ),
    Case(
        "step tools reordered",
        lambda d: step(d, "S01")["tools"].reverse(),
        PROCESS,
        (PE,),
        ("steps[S01].tools",),
        setup=two_step_tools,
    ),
    Case(
        "step gauges reordered",
        lambda d: step(d, "S03")["gauges"].reverse(),
        PROCESS,
        (PE,),
        ("steps[S03].gauges",),
        setup=two_step_gauges,
    ),
    Case(
        "step with pictures and tools added",
        add_step_with(
            tools=["FX-221"], images=[{"src": "img/s05-1.jpg", "caption": "Wipe the stop"}]
        ),
        PROCESS,
        (AL, PE),
        ("steps[S05]", "steps[S05].tools[FX-221]", "steps[S05].images[img/s05-1.jpg]"),
    ),
    Case("takt changed", lambda d: d.update(takt_s=100), PROCESS, (PE,), ("takt_s",)),
    Case(
        "standard WIP changed",
        lambda d: d.update(standard_wip=6),
        PROCESS,
        (PE,),
        ("standard_wip",),
    ),
    Case(
        "technique key point reworded",
        lambda d: step(d, "S01")["key_points"][0].update(text="Seat the part firmly"),
        PROCESS,
        (PE,),
        ("steps[S01].key_points[0].text",),
    ),
    Case(
        "technique key point removed",
        lambda d: step(d, "S02")["key_points"].pop(1),
        PROCESS,
        (PE,),
        ("steps[S02].key_points[1]",),
    ),
    Case(
        "ergonomic key point added",
        lambda d: step(d, "S04")["key_points"].append(
            {"text": "Tag at waist height", "type": "ergonomic"}
        ),
        PROCESS,
        (PE,),
        ("steps[S04].key_points[1]",),
    ),
    Case("area changed", lambda d: d.update(area="Machining"), PROCESS, (PE,), ("area",)),
    Case("cell changed", lambda d: d.update(cell="Cell 2"), PROCESS, (PE,), ("cell",)),
    Case("operation changed", lambda d: d.update(operation=50), PROCESS, (PE,), ("operation",)),
    Case(
        "owner role changed",
        lambda d: d.update(owner_role="quality_engineer"),
        PROCESS,
        (PE,),
        ("owner_role",),
    ),
    # --- quality-critical: checks, KC or quality key points, gauges, references, part numbers --
    Case(
        "check frequency changed",
        lambda d: step(d, "S03")["check"].update(frequency="every 10th part"),
        QUALITY,
        (PE, QE),
        ("steps[S03].check.frequency",),
    ),
    Case(
        "check reaction changed",
        lambda d: step(d, "S03")["check"].update(reaction="Call lead"),
        QUALITY,
        (PE, QE),
        ("steps[S03].check.reaction",),
    ),
    Case(
        "check characteristic changed",
        lambda d: step(d, "S03")["check"].update(characteristic="face finish"),
        QUALITY,
        (PE, QE),
        ("steps[S03].check.characteristic",),
    ),
    Case(
        "gauge swap",
        lambda d: step(d, "S03")["check"].update(gauge="GA-0460"),
        QUALITY,
        (PE, QE),
        ("steps[S03].check.gauge",),
    ),
    Case(
        "check added",
        add_check,
        QUALITY,
        (PE, QE),
        ("steps[S01].check", "steps[S01].check.reaction"),
    ),
    Case("check removed", remove_check, QUALITY, (PE, QE), ("steps[S03].check",)),
    Case(
        "key characteristic reworded",
        lambda d: step(d, "S03")["key_points"][0].update(text="No more than 1 light band"),
        QUALITY,
        (PE, QE),
        ("steps[S03].key_points[0].text",),
    ),
    Case(
        "kc flag set on a technique key point",
        lambda d: step(d, "S01")["key_points"][0].update(kc=True),
        QUALITY,
        (PE, QE),
        ("steps[S01].key_points[0].kc",),
    ),
    Case(
        "quality key point reworded",
        lambda d: step(d, "S04")["key_points"][0].update(text="Tag shows lot and date"),
        QUALITY,
        (PE, QE),
        ("steps[S04].key_points[0].text",),
    ),
    Case(
        "key point retyped technique to quality",
        lambda d: step(d, "S01")["key_points"][0].update(type="quality"),
        QUALITY,
        (PE, QE),
        ("steps[S01].key_points[0].type",),
    ),
    Case(
        "key point retyped quality to technique",
        lambda d: step(d, "S04")["key_points"][0].update(type="technique"),
        QUALITY,
        (PE, QE),
        ("steps[S04].key_points[0].type",),
    ),
    Case(
        "gauge tool added",
        lambda d: d["tools"].append({"id": "GA-0500", "name": "height gauge", "gauge": True}),
        QUALITY,
        (PE, QE),
        ("tools[GA-0500]",),
    ),
    Case("gauge tool removed", remove_tool("GA-0460"), QUALITY, (PE, QE), ("tools[GA-0460]",)),
    Case(
        "tool becomes a gauge",
        make_gauge("FX-221"),
        QUALITY,
        (PE, QE),
        ("tools[FX-221].gauge", "steps[S01].tools[FX-221]", "steps[S01].gauges[FX-221]"),
    ),
    Case(
        "step gauge added",
        lambda d: step(d, "S01").update(gauges=["GA-0460"]),
        QUALITY,
        (PE, QE),
        ("steps[S01].gauges[GA-0460]",),
    ),
    Case(
        "step gauge removed",
        lambda d: step(d, "S03").update(gauges=[]),
        QUALITY,
        (PE, QE),
        ("steps[S03].gauges[GA-0457]",),
    ),
    Case(
        "step gauge swapped",
        lambda d: step(d, "S03").update(gauges=["GA-0460"]),
        QUALITY,
        (PE, QE),
        ("steps[S03].gauges[GA-0457]", "steps[S03].gauges[GA-0460]"),
    ),
    Case(
        "step with a gauge and pictures added",
        add_step_with(
            gauges=["GA-0460"], images=[{"src": "img/s05-1.jpg", "caption": "Wipe the stop"}]
        ),
        QUALITY,
        (AL, PE, QE),
        ("steps[S05].gauges[GA-0460]", "steps[S05].images[img/s05-1.jpg]"),
    ),
    Case(
        "BOM revision pin changed",
        lambda d: d["references"]["bom"].update({"EX-1001": "C"}),
        QUALITY,
        (PE, QE),
        ("references.bom[EX-1001]",),
    ),
    Case(
        "BOM revision pin removed",
        lambda d: d["references"].update(bom={}),
        QUALITY,
        (PE, QE),
        ("references.bom[EX-1001]",),
    ),
    Case(
        "BOM revision pin added with its part",
        lambda d: (
            d["part_numbers"].append("EX-1002"),
            d["references"]["bom"].update({"EX-1002": "A"}),
        ),
        QUALITY,
        (PE, QE),
        ("part_numbers", "references.bom[EX-1002]"),
    ),
    Case(
        "PFMEA reference changed",
        lambda d: d["references"].update(pfmea="PF-119"),
        QUALITY,
        (PE, QE),
        ("references.pfmea",),
    ),
    Case(
        "control plan reference removed",
        lambda d: d["references"].update(control_plan=None),
        QUALITY,
        (PE, QE),
        ("references.control_plan",),
    ),
    Case(
        "drawing reference changed",
        lambda d: d["references"].update(drawing="EX-1002"),
        QUALITY,
        (PE, QE),
        ("references.drawing",),
    ),
    Case(
        "part number added",
        lambda d: d["part_numbers"].append("EX-1002"),
        QUALITY,
        (PE, QE),
        ("part_numbers",),
    ),
    Case(
        "step with a check removed",
        remove_step("S03"),
        QUALITY,
        (AL, PE, QE),
        ("steps[S03]", "steps[S03].check", "steps[S03].check.gauge", "steps[S03].key_points[0]"),
    ),
    Case(
        "step with a check added",
        add_step_with_check,
        QUALITY,
        (AL, PE, QE),
        ("steps[S05]", "steps[S05].check.gauge"),
    ),
    # --- safety: hazards, PPE, safety key points ----------------------------------------------
    Case("PPE added", lambda d: d["ppe"].append("hearing protection"), SAFETY, (PE, EHS), ("ppe",)),
    Case("PPE removed", lambda d: d.update(ppe=[]), SAFETY, (PE, EHS), ("ppe",)),
    Case(
        "hazard added",
        lambda d: d["hazards"].append("slurry splash"),
        SAFETY,
        (PE, EHS),
        ("hazards",),
    ),
    Case(
        "hazard reworded",
        lambda d: d.update(hazards=["pinch point at the ram"]),
        SAFETY,
        (PE, EHS),
        ("hazards",),
    ),
    Case(
        "safety key point added",
        lambda d: step(d, "S04")["key_points"].append({"text": "Wear gloves", "type": "safety"}),
        SAFETY,
        (PE, EHS),
        ("steps[S04].key_points[1]",),
    ),
    Case(
        "safety key point reworded",
        lambda d: step(d, "S02")["key_points"][0].update(
            text="Hands clear of the ram at all times"
        ),
        SAFETY,
        (PE, EHS),
        ("steps[S02].key_points[0].text",),
    ),
    Case(
        "safety key point removed",
        lambda d: step(d, "S02")["key_points"].pop(0),
        SAFETY,
        (PE, EHS),
        ("steps[S02].key_points[0]",),
    ),
    Case(
        "key point retyped technique to safety",
        lambda d: step(d, "S02")["key_points"][1].update(type="safety"),
        SAFETY,
        (PE, EHS),
        ("steps[S02].key_points[1].type",),
    ),
    Case(
        "step with a safety key point removed",
        remove_step("S02"),
        SAFETY,
        (AL, PE, EHS),
        ("steps[S02]", "steps[S02].key_points[0]"),
    ),
    Case(
        "safety key point moves behind another",
        swap_key_points("S02", 0, 1),
        SAFETY,
        (PE, EHS),
        ("steps[S02].key_points",),
    ),
    Case(
        "quality key point moves behind another",
        swap_key_points("S03", 0, 1),
        QUALITY,
        (PE, QE),
        ("steps[S03].key_points",),
    ),
    # --- several classes at once ---------------------------------------------------------------
    Case(
        "minor and process",
        lambda d: (
            d.update(title="Press and inspect part"),
            step(d, "S04")["time_s"].update(manual=11),
        ),
        PROCESS,
        (AL, PE),
        ("title", "steps[S04].time_s.manual"),
    ),
    Case(
        "process and quality",
        lambda d: (
            step(d, "S04")["time_s"].update(manual=11),
            step(d, "S03")["check"].update(frequency="every 10th part"),
        ),
        QUALITY,
        (PE, QE),
        ("steps[S04].time_s.manual", "steps[S03].check.frequency"),
    ),
    Case(
        "quality and safety",
        lambda d: (
            step(d, "S03")["check"].update(gauge="GA-0460"),
            d["hazards"].append("slurry splash"),
        ),
        SAFETY,
        (PE, QE, EHS),
        ("steps[S03].check.gauge", "hazards"),
    ),
    Case(
        "all four classes",
        lambda d: (
            d.update(title="Press and inspect part"),
            step(d, "S04")["time_s"].update(manual=11),
            step(d, "S03")["check"].update(gauge="GA-0460"),
            d["ppe"].append("gloves"),
        ),
        SAFETY,
        (AL, PE, QE, EHS),
        ("title", "steps[S04].time_s.manual", "steps[S03].check.gauge", "ppe"),
    ),
)


def edited(case: Case) -> tuple[Document, Document]:
    data = base_data(case.translations)
    if case.setup:
        case.setup(data)
    base = Document.model_validate(deepcopy(data))
    case.mutate(data)
    return base, Document.model_validate(data)


@pytest.mark.parametrize("case", CASES, ids=lambda c: c.name)
def test_every_rule_row(case: Case):
    base, proposed = edited(case)
    result = analyze(base, proposed)
    assert result.code_class == case.change_class
    assert result.final_class == case.change_class
    assert result.roles == case.roles
    assert result.trial_required is case.trial
    assert set(case.includes) <= set(result.paths), sorted(set(case.includes) - set(result.paths))


def test_every_rule_in_the_table_is_exercised_by_a_case():
    seen: set[str] = set()
    for case in CASES:
        for path in analyze(*edited(case)).paths:
            rule = rule_for(shape_of(path))
            if rule is not None:
                seen.add(rule.name)
    assert seen == {r.name for r in RULES}


def test_every_class_has_a_case():
    assert {c.change_class for c in CASES} == set(ChangeClass)


# --- the rule table covers every field of the models --------------------------------------------


def _submodel(annotation: Any) -> tuple[type[BaseModel] | None, bool]:
    """The model inside an annotation, and whether it sits in a list or mapping."""
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        return annotation, False
    for arg in get_args(annotation):
        sub, _ = _submodel(arg)
        if sub is not None:
            return sub, get_origin(annotation) in (list, dict)
    return None, False


def _field_shapes(model: type[BaseModel], prefix: str = "") -> list[str]:
    """Every shape a diff can emit: leaves, and the element path of each list or mapping."""
    out: list[str] = []
    for name, info in model.model_fields.items():
        path = f"{prefix}{name}"
        sub, is_container = _submodel(info.annotation)
        if sub is None:
            out.append(path)
        elif is_container:
            out.append(f"{path}[]")
            out.extend(_field_shapes(sub, f"{path}[]."))
        else:
            out.extend(_field_shapes(sub, f"{path}."))
    return out


def test_every_model_field_is_ruled_or_deliberately_ignored():
    shapes = _field_shapes(Document)
    assert "steps[].check.gauge" in shapes and "translations[].steps[].what" in shapes
    for shape in shapes:
        ruled = [r.name for r in RULES if r.matches(shape)]
        ignored = is_ignored(shape)
        assert len(ruled) + ignored == 1, f"{shape}: rules={ruled}, ignored={ignored}"


def test_ignored_fields_are_the_ones_the_workflow_owns():
    assert {p.pattern for p in IGNORED} >= {"doc_id", "revision", "status", "effective"}


def test_unknown_paths_fail_closed_to_quality_critical():
    assert classify_change("steps[S01].a_new_field") == QUALITY
    assert classify_change("status") == QUALITY
    assert classify(["something.else"]).change_class == QUALITY


# --- diff completeness: no valid edit to any field can go unnoticed ---------------------------


def _leaves(node: Any, path: tuple[Any, ...] = ()):
    if isinstance(node, dict):
        for key, value in node.items():
            yield from _leaves(value, (*path, key))
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from _leaves(value, (*path, index))
    elif node is not None:
        yield path, node


def _changed_value(value: Any) -> Any:
    if isinstance(value, bool):
        return not value
    if isinstance(value, int | float):
        return value + 1
    return f"{value} x"


def _set_at(data: dict[str, Any], path: tuple[Any, ...], value: Any) -> None:
    node: Any = data
    for part in path[:-1]:
        node = node[part]
    node[path[-1]] = value


def test_editing_any_single_field_is_never_missed_by_the_diff():
    """Change each leaf of a fully populated document; every edit the models accept must be seen."""
    base = base_doc()
    tested = 0
    for path, value in _leaves(base_data()):
        data = base_data()
        _set_at(data, path, _changed_value(value))
        try:
            proposed = Document.model_validate(data)
        except ValueError:
            continue  # the models reject this edit (pattern, uniqueness, cross-field rule)
        tested += 1
        changes = diff(base, proposed)
        if path[0] in {"doc_id", "revision", "status", "effective", "history"}:
            assert changes == [], path
        else:
            assert changes, f"an edit to {path} was not seen by the diff"
    assert tested >= 50, tested


# --- diff behaviour -------------------------------------------------------------------------


def test_an_identical_revision_touches_nothing():
    base = base_doc()
    result = analyze(base, base_doc())
    assert result.changes == () and result.code_class is None and result.final_class is None
    assert result.roles == () and result.trial_required is False and result.references == ()


def test_workflow_owned_fields_are_not_part_of_an_edit():
    data = base_data()
    data.update(revision="D", status="in_review", effective="2027-01-04")
    data["history"].append({"rev": "D", "date": "2027-01-04", "change": "x"})
    assert diff(base_doc(), Document.model_validate(data)) == []


def test_documents_with_different_ids_cannot_be_compared():
    other = base_data()
    other["doc_id"] = "SW-TST-101"
    with pytest.raises(ValueError, match="different documents"):
        diff(base_doc(), Document.model_validate(other))


def test_steps_are_matched_by_id_so_renumbering_is_not_a_rewrite():
    data = base_data(translations=False)
    for s in data["steps"]:
        s["n"] += 10
    changes = diff(base_doc(translations=False), Document.model_validate(data))
    assert paths(changes) == [f"steps[S0{i}].n" for i in range(1, 5)]
    assert {classify_change(c) for c in changes} == {PROCESS}


def test_without_step_ids_steps_are_matched_by_number():
    base, proposed = base_data(translations=False), base_data(translations=False)
    for d in (base, proposed):
        for s in d["steps"]:
            del s["id"]
    proposed["steps"][2]["check"]["gauge"] = "GA-0460"
    changes = diff(Document.model_validate(base), Document.model_validate(proposed))
    assert paths(changes) == ["steps[3].check.gauge"]


def test_dropping_step_ids_in_a_proposal_is_reported():
    proposed = base_data(translations=False)
    for s in proposed["steps"]:
        del s["id"]
    result = paths(diff(base_doc(translations=False), Document.model_validate(proposed)))
    assert result == [f"steps[{i}].id" for i in range(1, 5)]


def test_inserting_a_key_point_does_not_make_later_ones_look_changed():
    data = base_data(translations=False)
    step(data, "S01")["key_points"].insert(
        0, {"text": "Check the stop is clean", "type": "technique"}
    )
    changes = diff(base_doc(translations=False), Document.model_validate(data))
    assert {c.kind for c in changes} == {"added"}
    assert paths(changes)[0] == "steps[S01].key_points[0]"


def test_reordering_technique_key_points_beside_a_safety_one_stays_process():
    before = base_data(translations=False)
    step(before, "S02")["key_points"].append(
        {"text": "Check the recipe twice", "type": "technique"}
    )
    after = deepcopy(before)
    swap_key_points("S02", 1, 2)(after)
    result = analyze(Document.model_validate(before), Document.model_validate(after))
    assert result.paths[0] == "steps[S02].key_points"
    assert result.code_class == PROCESS and result.roles == (PE,)


def test_swapping_two_key_points_is_reported_with_both_in_the_class():
    data = base_data(translations=False)
    swap_key_points("S02", 0, 1)(data)
    changes = diff(base_doc(translations=False), Document.model_validate(data))
    reorder = next(c for c in changes if c.kind == "reordered")
    assert reorder.path == "steps[S02].key_points"
    assert set(reorder.tags) == {"key_point:safety", "key_point:technique"}


def test_changes_carry_the_content_on_both_sides():
    data = base_data(translations=False)
    step(data, "S03")["check"]["gauge"] = "GA-0460"
    (change,) = diff(base_doc(translations=False), Document.model_validate(data))
    assert (change.kind, change.before, change.after) == ("changed", "GA-0457", "GA-0460")


# --- classify -------------------------------------------------------------------------------


def test_classify_takes_the_most_severe_class_and_the_union_of_roles():
    result = classify(["title", "steps[S01].time_s.manual", "steps[S03].check.gauge"])
    assert result.change_class == QUALITY
    assert result.touched == (MINOR, PROCESS, QUALITY)
    assert result.roles == (AL, PE, QE)
    assert result.trial_required


def test_classify_nothing_is_no_class_and_no_approvers():
    result = classify([])
    assert result.change_class is None and result.roles == () and not result.trial_required


def test_bare_paths_are_classified_at_the_most_severe_class_their_shape_allows():
    assert classify_change("steps[S01].key_points[0].text") == SAFETY
    assert classify_change("tools[FX-221].name") == QUALITY


def test_a_trial_is_required_from_process_upward():
    assert [classify(p).trial_required for p in (["title"], ["takt_s"], ["hazards"])] == [
        False,
        True,
        True,
    ]


def test_roles_for_each_class_alone():
    assert [roles_for([c]) for c in ChangeClass] == [(AL,), (PE,), (PE, QE), (PE, EHS)]


# --- final class = the more severe of model and code ------------------------------------------


@pytest.mark.parametrize(
    ("model", "code_case", "final", "raised"),
    [
        (None, "title reworded", MINOR, False),
        ("minor", "gauge swap", QUALITY, True),
        ("process", "gauge swap", QUALITY, True),
        ("quality_critical", "gauge swap", QUALITY, False),
        ("safety", "title reworded", SAFETY, False),
        ("quality_critical", "title reworded", QUALITY, False),
        ("minor", "PPE added", SAFETY, True),
        ("MINOR", "title reworded", MINOR, False),
        (QUALITY, "steps reordered", QUALITY, False),
    ],
)
def test_final_class_is_the_more_severe_and_code_never_lowers_it(model, code_case, final, raised):
    case = next(c for c in CASES if c.name == code_case)
    result = analyze(*edited(case), model_class=model)
    assert result.final_class == final
    assert result.raised_by_code is raised


def test_a_model_class_above_the_code_class_adds_its_approvers():
    case = next(c for c in CASES if c.name == "title reworded")
    result = analyze(*edited(case), model_class="safety")
    assert result.code_class == MINOR and result.final_class == SAFETY
    assert result.roles == (AL, PE, EHS)
    assert result.trial_required


def test_code_never_lowers_a_class_for_any_pair():
    for model in ChangeClass:
        for case in CASES:
            result = analyze(*edited(case), model_class=model)
            assert result.final_class >= model
            assert result.final_class >= result.code_class
            assert result.final_class == more_severe(model, result.code_class)
            assert result.raised_by_code is (result.code_class > model)


def test_an_unknown_model_class_is_an_error():
    with pytest.raises(ValueError, match="unknown change class"):
        analyze(base_doc(), base_doc(), model_class="catastrophic")


@pytest.mark.parametrize(
    ("text", "expected"),
    [("quality-critical", QUALITY), (" Safety ", SAFETY), ("process", PROCESS)],
)
def test_class_labels_parse(text, expected):
    assert ChangeClass.parse(text) == expected
    assert ChangeClass.parse(expected) == expected


# --- cycle time against takt ------------------------------------------------------------------


def test_cycle_time_is_manual_plus_walk_before_and_after():
    base = base_data(translations=False)
    base_result = analyze(base_doc(translations=False), Document.model_validate(base))
    assert (base_result.cycle_before_s, base_result.cycle_after_s) == (50, 50)

    data = base_data(translations=False)
    step(data, "S02")["time_s"].update(auto=500)  # machine time never counts
    step(data, "S04")["time_s"].update(manual=20, walk=5)
    result = analyze(base_doc(translations=False), Document.model_validate(data))
    assert (result.cycle_before_s, result.cycle_after_s) == (50, 63)
    assert result.takt_warning is None


def test_a_cycle_over_takt_warns_with_both_numbers():
    data = base_data(translations=False)
    step(data, "S01")["time_s"].update(manual=60)
    result = analyze(base_doc(translations=False), Document.model_validate(data))
    assert result.cycle_after_s == 100 and result.takt_exceeded
    assert result.takt_warning == (
        "Operator cycle time 100 s exceeds takt 95 s (was 50 s against takt 95 s)"
    )


def test_lowering_takt_can_trigger_the_warning_without_touching_time():
    data = base_data(translations=False)
    data["takt_s"] = 40
    result = analyze(base_doc(translations=False), Document.model_validate(data))
    assert result.takt_exceeded and "takt 40 s" in result.takt_warning


# --- references to update -----------------------------------------------------------------------


def _refs(mutate: Mutation, translations: bool = False):
    data = base_data(translations)
    mutate(data)
    return analyze(base_doc(translations), Document.model_validate(data)).references


def test_touching_a_check_flags_the_control_plan_and_pfmea():
    refs = _refs(lambda d: step(d, "S03")["check"].update(frequency="every 10th part"))
    assert [(r.kind, r.reference) for r in refs] == [
        ("control_plan", "CP-118"),
        ("pfmea", "PF-118"),
    ]
    assert refs[0].because == ("steps[S03].check.frequency",)


def test_touching_a_key_characteristic_flags_them_even_without_a_check():
    refs = _refs(lambda d: step(d, "S03")["key_points"][0].update(text="No more than 1 light band"))
    assert [r.kind for r in refs] == ["control_plan", "pfmea"]


def test_removing_a_step_with_a_check_flags_them():
    assert [r.kind for r in _refs(remove_step("S03"))] == ["control_plan", "pfmea"]


def test_other_changes_do_not_flag_references():
    assert _refs(lambda d: step(d, "S01")["time_s"].update(manual=11)) == ()
    assert (
        _refs(lambda d: step(d, "S04")["key_points"][0].update(text="Tag shows lot and date")) == ()
    )
    assert _refs(lambda d: d["ppe"].append("gloves")) == ()


def test_a_document_with_no_control_plan_on_file_says_so():
    data = base_data(translations=False)
    data["references"]["control_plan"] = None
    base = Document.model_validate(data)
    proposed = base_data(translations=False)
    proposed["references"]["control_plan"] = None
    step(proposed, "S03")["check"]["frequency"] = "every 10th part"
    refs = analyze(base, Document.model_validate(proposed)).references
    assert refs[0].reference is None


def test_the_analysis_serialises_for_the_approval_email_and_the_audit_record():
    case = next(c for c in CASES if c.name == "gauge swap")
    data = analyze(*edited(case), model_class="minor").to_dict()
    assert data["model_class"] == "minor" and data["code_class"] == "quality_critical"
    assert data["final_class"] == "quality_critical" and data["raised_by_code"] is True
    assert data["required_roles"] == ["process_engineer", "quality_engineer"]
    assert data["changes"][0]["path"] == "steps[S03].check.gauge"
