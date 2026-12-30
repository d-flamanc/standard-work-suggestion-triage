"""Printable standard work sheets, in Markdown and HTML.

The sheet is rendered from a document by fixed templates; nothing here calls a model. The top is the
document title above one row of identifying fields (document, revision, status, effective, area,
cell, operation, owner role, takt, standard WIP). The steps table is the familiar job-instruction
layout (important step, key points, reason, time, built-in quality check) with one extra column for
the tools and gauges a step uses. A step's pictures sit inside its "important step" cell, and tool
and gauge photos sit in the tools column. The bill of materials is not printed: the sheet shows the
reference to the controlled BOM document.
"""

from __future__ import annotations

from typing import Any

from jinja2 import Environment, PackageLoader, select_autoescape

from .metrics import machine_time_s, takt_check
from .models import Document

LABELS: dict[str, Any] = {
    "document": "Document",
    "revision": "Revision",
    "status": "Status",
    "effective": "Effective",
    "area": "Area",
    "cell": "Cell",
    "operation": "Operation",
    "parts": "Part numbers",
    "owner": "Owner role",
    "takt": "Takt",
    "cycle": "Cycle time",
    "cycle_basis": "manual + walk",
    "against_takt": "against takt",
    "machine": "Machine time",
    "wip": "Standard WIP",
    "ppe": "PPE",
    "high_energy": "High energy",
    "low_energy": "Low energy",
    "tools": "Tools and gauges",
    "tools_gauges": "Tools / gauges",
    "tool_list": "Tools",
    "gauge_list": "Gauges",
    "gauge": "Gauge",
    "check_marker": "check",
    "none": "None",
    "steps": "Steps",
    "step": "Step",
    "important_step": "Important step",
    "key_points": "Key points",
    "reason": "Reason",
    "time": "Time (s)",
    "manual": "Manual",
    "auto": "Auto",
    "walk": "Walk",
    "check": "Quality check",
    "characteristic": "Characteristic",
    "frequency": "Frequency",
    "reaction": "Reaction",
    "references": "References",
    "step_ppe": "Extra PPE",
    "step_reference": "See",
    "energy": {
        "gravity": "Gravity",
        "motion": "Motion",
        "mechanical": "Mechanical",
        "temperature": "Temperature",
        "pressure": "Pressure",
        "electrical": "Electrical",
        "chemical_radiation": "Chemical / radiation",
        "other": "Other",
    },
    "pfmea": "PFMEA",
    "control_plan": "Control plan",
    "drawing": "Drawing",
    "bom": "Bill of materials",
    "history": "Revision history",
    "rev": "Rev",
    "date": "Date",
    "change": "Change",
    "suggestion": "Suggestion",
    "fits": "fits within takt",
    "exceeds": "EXCEEDS takt",
    "signoff": "Operator sign-off",
    "name": "Name",
    "initials": "Initials",
    "types": {
        "safety": "Safety",
        "quality": "Quality",
        "technique": "Technique",
        "ergonomic": "Ergonomic",
    },
}


def _cell(text: str) -> str:
    """Make text safe inside a Markdown table cell."""
    return str(text).replace("|", "\\|").replace("\n", "<br>")


def _env() -> Environment:
    env = Environment(
        loader=PackageLoader("standard_work", "templates"),
        autoescape=select_autoescape(enabled_extensions=("html.j2",), default_for_string=False),
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
    )
    env.filters["md_cell"] = _cell
    return env


def build_sheet(doc: Document) -> dict[str, Any]:
    """Everything a template needs, with the time arithmetic done."""
    labels = LABELS
    tools_by_id = {t.id: t for t in doc.tools}

    def tool_view(tool_id: str, check_gauge: bool = False) -> dict[str, Any]:
        tool = tools_by_id[tool_id]
        return {
            "id": tool.id,
            "name": tool.name,
            "gauge": tool.gauge,
            "image": tool.image,
            "check": check_gauge,
        }

    steps = []
    for step in doc.steps:
        check_gauge = step.check.gauge if step.check else None
        steps.append(
            {
                "n": step.n,
                "what": step.what,
                "why": step.why,
                "key_points": [
                    {
                        "text": kp.text,
                        "type": kp.type.value,
                        "type_label": labels["types"][kp.type.value],
                        "kc": kp.kc,
                    }
                    for kp in step.key_points
                ],
                "time": step.time_s,
                "check": step.check,
                "ppe": step.ppe,
                "reference": step.reference,
                "images": [{"src": img.src, "caption": img.caption} for img in step.images],
                "tools": [tool_view(t) for t in step.tools],
                "gauges": [tool_view(g, g == check_gauge) for g in step.all_gauges],
            }
        )

    tools = [tool_view(tool.id) for tool in doc.tools]

    tak = takt_check(doc)
    return {
        "labels": labels,
        "doc_id": doc.doc_id,
        "title": doc.title,
        "revision": doc.revision,
        "status": doc.status.value,
        "effective": doc.effective.isoformat() if doc.effective else None,
        "area": doc.area,
        "cell": doc.cell,
        "operation": doc.operation,
        "owner_role": doc.owner_role,
        "takt_s": doc.takt_s,
        "cycle_time_s": tak.cycle_time_s,
        "machine_time_s": machine_time_s(doc),
        "takt_exceeded": tak.exceeds,
        "standard_wip": doc.standard_wip,
        "ppe": doc.ppe,
        "high_energy": [
            {
                "hazard": h.hazard,
                "category": h.category.value,
                "category_label": labels["energy"][h.category.value],
                "text": f"{h.hazard} ({labels['energy'][h.category.value].lower()})",
            }
            for h in doc.hazards.high_energy
        ],
        "low_energy": doc.hazards.low_energy,
        "tools": tools,
        "references": [
            (labels[name], value)
            for name, value in (
                ("parts", ", ".join(doc.part_numbers)),
                ("pfmea", doc.references.pfmea),
                ("control_plan", doc.references.control_plan),
                ("drawing", doc.references.drawing),
                ("bom", doc.references.bom),
            )
            if value
        ],
        "steps": steps,
        "history": doc.history,
    }


def _base(image_base: str) -> str:
    """A prefix for image paths that always ends in a slash, unless it is empty."""
    return image_base if not image_base or image_base.endswith("/") else image_base + "/"


def render_markdown(doc: Document, image_base: str = "") -> str:
    return (
        _env().get_template("sheet.md.j2").render(s=build_sheet(doc), image_base=_base(image_base))
    )


def render_html(doc: Document, image_base: str = "") -> str:
    return (
        _env()
        .get_template("sheet.html.j2")
        .render(s=build_sheet(doc), image_base=_base(image_base))
    )
