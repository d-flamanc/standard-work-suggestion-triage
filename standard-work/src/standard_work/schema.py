"""The published JSON Schema, generated from the Pydantic models.

``schema/standard-work.schema.json`` is a build artifact for editors and other consumers. A test and
``sw schema --check`` fail when the committed file differs from what the models generate.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .models import Document

SCHEMA_ID = (
    "https://raw.githubusercontent.com/d-flamanc/standard-work-suggestion-triage/main/"
    "standard-work/schema/standard-work.schema.json"
)
SCHEMA_PATH = Path(__file__).resolve().parents[2] / "schema" / "standard-work.schema.json"


def json_schema() -> dict[str, Any]:
    body = Document.model_json_schema()
    body.pop("title", None)
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": SCHEMA_ID,
        "title": "Standard work document",
        "description": (
            "One revision of one standard work document: a TWI Job Instruction breakdown with "
            "time, a built-in-quality check per step and revision control. Cross-field rules "
            "(unique step ids, check gauges that exist in tools, translation lengths) are "
            "enforced by the validator, not by this schema."
        ),
        **body,
    }


def schema_text() -> str:
    return json.dumps(json_schema(), indent=2, ensure_ascii=False) + "\n"
