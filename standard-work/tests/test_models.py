"""Models, revision letters and YAML round trips."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from standard_work.models import Document, next_revision, revision_index
from standard_work.yamlio import dump_yaml, load_document, load_yaml_text
from tests.builders import base_data, base_doc
from tests.paths import SEED_DIR


def test_template_example_from_the_design_validates_without_step_ids():
    data = load_yaml_text(
        """
doc_id: SW-LAP-010
title: Lap and inspect seal face
area: Finishing
cell: Lapping 2
operation: 40
part_numbers: [EX-1001, EX-1002]
revision: C
status: released
effective: 2026-11-02
owner_role: process_engineer
takt_s: 95
standard_wip: 4
ppe: [safety glasses, cut-resistant gloves]
hazards:
  high_energy:
    - {hazard: pinch point at lap plate, category: mechanical}
  low_energy: [slurry splash]
tools:
  - {id: FX-221, name: ring carrier, image: img/tools/fx-221.jpg}
  - {id: GA-0457, name: optical flat, gauge: true, image: img/tools/ga-0457.jpg}
references: {pfmea: PF-118, control_plan: CP-118, drawing: EX-1001, bom: BM-118}
steps:
  - n: 6
    what: Check flatness
    key_points:
      - {text: "No more than 2 light bands", type: quality, kc: true}
      - {text: "Wipe face with lint-free cloth first", type: technique}
    why: Out-of-flat faces leak in the field
    time_s: {manual: 18, auto: 0, walk: 3}
    tools: [FX-221]
    gauges: [GA-0457]
    check:
      characteristic: face flatness
      gauge: GA-0457
      frequency: every 5th ring
      reaction: Stop, quarantine back to last good check, call lead
    images:
      - {src: img/sw-lap-010/s06-1.jpg, caption: Place the flat on the face}
      - {src: img/sw-lap-010/s06-2.jpg, caption: Count the light bands}
history:
  - {rev: C, date: 2026-11-02, change: Added slurry splash hazard, suggestion: SW-2026-0098}
"""
    )
    doc = Document.model_validate(data)
    assert not doc.uses_step_ids
    assert doc.steps[0].key == "6"
    assert [i.src for i in doc.steps[0].images] == [
        "img/sw-lap-010/s06-1.jpg",
        "img/sw-lap-010/s06-2.jpg",
    ]
    assert doc.steps[0].tools == ["FX-221"]
    assert doc.steps[0].all_gauges == ["GA-0457"]
    assert doc.references.bom == "BM-118"


def test_a_check_gauge_counts_as_a_step_gauge_even_when_not_listed():
    data = base_data()
    step = next(s for s in data["steps"] if s["id"] == "S03")
    step["gauges"] = []
    doc = Document.model_validate(data)
    assert doc.step_by_key("S03").all_gauges == ["GA-0457"]


def test_the_single_picture_field_of_earlier_documents_is_rejected():
    data = base_data()
    data["steps"][0]["image"] = "img/s01.jpg"
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        Document.model_validate(data)


@pytest.mark.parametrize(
    ("rev", "expected"),
    [("A", "B"), ("C", "D"), ("Y", "Z"), ("Z", "AA"), ("AA", "AB"), ("AZ", "BA")],
)
def test_next_revision_letter(rev, expected):
    assert next_revision(rev) == expected
    assert revision_index(expected) == revision_index(rev) + 1


def test_step_key_is_the_id_when_present_else_the_number():
    doc = base_doc()
    assert [s.key for s in doc.steps] == ["S01", "S02", "S03", "S04"]
    data = base_data()
    for step in data["steps"]:
        del step["id"]
    assert [s.key for s in Document.model_validate(data).steps] == ["1", "2", "3", "4"]


def test_unknown_fields_are_rejected():
    data = base_data()
    data["steps"][0]["key_points"][0]["severity"] = "high"
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        Document.model_validate(data)


def test_yaml_round_trip_preserves_every_seed_document():
    for path in sorted(SEED_DIR.glob("*.yaml")):
        doc = load_document(path)
        assert Document.model_validate(load_yaml_text(dump_yaml(doc))) == doc, path.name
