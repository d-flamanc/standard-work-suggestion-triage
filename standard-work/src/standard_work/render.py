"""Printable standard work sheets, in Markdown and HTML.

The sheet is rendered from a document by fixed templates; nothing here calls a model. A language
other than English uses the document's own translation, falling back to the English text field by
field.
"""

from __future__ import annotations

from typing import Any

from jinja2 import Environment, PackageLoader, select_autoescape

from .metrics import machine_time_s, takt_check
from .models import Document

LABELS: dict[str, dict[str, Any]] = {
    "en": {
        "revision": "Revision",
        "status": "Status",
        "effective": "Effective",
        "area": "Area",
        "cell": "Cell",
        "operation": "Operation",
        "parts": "Part numbers",
        "owner": "Owner",
        "takt": "Takt",
        "cycle": "Operator cycle time",
        "machine": "Machine time",
        "wip": "Standard WIP",
        "ppe": "Required PPE",
        "hazards": "Hazards",
        "tools": "Tools and gauges",
        "gauge": "Gauge",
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
        "pfmea": "PFMEA",
        "control_plan": "Control plan",
        "drawing": "Drawing",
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
        "statuses": {
            "draft": "Draft",
            "in_review": "In review",
            "trial": "Trial",
            "released": "Released",
            "obsolete": "Obsolete",
        },
    },
    "es": {
        "revision": "Revisión",
        "status": "Estado",
        "effective": "Vigente desde",
        "area": "Área",
        "cell": "Celda",
        "operation": "Operación",
        "parts": "Números de parte",
        "owner": "Responsable",
        "takt": "Takt",
        "cycle": "Tiempo de ciclo del operador",
        "machine": "Tiempo de máquina",
        "wip": "WIP estándar",
        "ppe": "EPP requerido",
        "hazards": "Peligros",
        "tools": "Herramientas y calibres",
        "gauge": "Calibre",
        "none": "Ninguno",
        "steps": "Pasos",
        "step": "Paso",
        "important_step": "Paso importante",
        "key_points": "Puntos clave",
        "reason": "Razón",
        "time": "Tiempo (s)",
        "manual": "Manual",
        "auto": "Auto",
        "walk": "Caminar",
        "check": "Verificación de calidad",
        "characteristic": "Característica",
        "frequency": "Frecuencia",
        "reaction": "Reacción",
        "references": "Referencias",
        "pfmea": "AMEF",
        "control_plan": "Plan de control",
        "drawing": "Plano",
        "history": "Historial de revisiones",
        "rev": "Rev",
        "date": "Fecha",
        "change": "Cambio",
        "suggestion": "Sugerencia",
        "fits": "cabe dentro del takt",
        "exceeds": "EXCEDE el takt",
        "signoff": "Firma del operador",
        "name": "Nombre",
        "initials": "Iniciales",
        "types": {
            "safety": "Seguridad",
            "quality": "Calidad",
            "technique": "Técnica",
            "ergonomic": "Ergonomía",
        },
        "statuses": {
            "draft": "Borrador",
            "in_review": "En revisión",
            "trial": "Prueba",
            "released": "Vigente",
            "obsolete": "Obsoleto",
        },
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


def build_sheet(doc: Document, lang: str = "en") -> dict[str, Any]:
    """Everything a template needs, with the language resolved and the time arithmetic done."""
    translation = None
    if lang != "en":
        translation = doc.translations.get(lang)
        if translation is None:
            raise ValueError(f"{doc.doc_id} rev {doc.revision} has no '{lang}' translation")
    labels = LABELS.get(lang, LABELS["en"])
    by_step = {t.step: t for t in translation.steps} if translation else {}

    steps = []
    for step in doc.steps:
        st = by_step.get(step.key)
        kp_texts = st.key_points if st and st.key_points else [kp.text for kp in step.key_points]
        steps.append(
            {
                "n": step.n,
                "what": (st.what if st and st.what else step.what),
                "why": (st.why if st and st.why else step.why),
                "key_points": [
                    {
                        "text": text,
                        "type": kp.type.value,
                        "type_label": labels["types"][kp.type.value],
                        "kc": kp.kc,
                    }
                    for text, kp in zip(kp_texts, step.key_points, strict=True)
                ],
                "time": step.time_s,
                "check": step.check,
                "image": step.image,
            }
        )

    tak = takt_check(doc)
    return {
        "lang": lang,
        "labels": labels,
        "doc_id": doc.doc_id,
        "title": (translation.title if translation and translation.title else doc.title),
        "revision": doc.revision,
        "status": doc.status.value,
        "status_label": labels["statuses"][doc.status.value],
        "effective": doc.effective.isoformat() if doc.effective else None,
        "area": doc.area,
        "cell": doc.cell,
        "operation": doc.operation,
        "part_numbers": doc.part_numbers,
        "owner_role": doc.owner_role,
        "takt_s": doc.takt_s,
        "cycle_time_s": tak.cycle_time_s,
        "machine_time_s": machine_time_s(doc),
        "takt_exceeded": tak.exceeds,
        "standard_wip": doc.standard_wip,
        "ppe": (translation.ppe if translation and translation.ppe else doc.ppe),
        "hazards": (translation.hazards if translation and translation.hazards else doc.hazards),
        "tools": doc.tools,
        "references": [
            (labels[name], value)
            for name, value in (
                ("pfmea", doc.references.pfmea),
                ("control_plan", doc.references.control_plan),
                ("drawing", doc.references.drawing),
            )
            if value
        ],
        "steps": steps,
        "history": doc.history,
    }


def render_markdown(doc: Document, lang: str = "en") -> str:
    return _env().get_template("sheet.md.j2").render(s=build_sheet(doc, lang))


def render_html(doc: Document, lang: str = "en", image_base: str = "") -> str:
    return (
        _env().get_template("sheet.html.j2").render(s=build_sheet(doc, lang), image_base=image_base)
    )
