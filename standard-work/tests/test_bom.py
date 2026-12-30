"""Parts and bills of material: loading, integrity, materials at an operation, where-used."""

from __future__ import annotations

import json
import shutil
from copy import deepcopy
from typing import Any

import pytest
import yaml
from pydantic import ValidationError

from standard_work.bom import (
    Bom,
    PartMaster,
    PartsLibrary,
    document_problems,
    materials_for,
    where_used,
)
from standard_work.cli import main
from standard_work.library import DocumentLibrary
from standard_work.models import Document, Status
from standard_work.yamlio import load_document, write_document
from tests.builders import base_data
from tests.paths import PARTS_DIR, SEED_DIR

SEED_FILES = sorted(SEED_DIR.glob("*.yaml"))


def part(part_no: str, kind: str = "buy", uom: str = "ea") -> dict[str, Any]:
    return {"part_no": part_no, "description": f"Part {part_no}", "kind": kind, "uom": uom}


def bom(part_no: str, revision: str, *lines: tuple[str, int]) -> Bom:
    return Bom.model_validate(
        {
            "part_no": part_no,
            "revision": revision,
            "effective": "2026-01-05",
            "lines": [{"component": c, "qty": 1, "uom": "ea", "operation": op} for c, op in lines],
        }
    )


def library(*boms: Bom, parts: tuple[str, ...] = ("EX-1001", "EX-9001", "EX-9002")) -> PartsLibrary:
    return PartsLibrary(PartMaster.model_validate({"parts": [part(p) for p in parts]}), list(boms))


def document(**changes: Any) -> Document:
    data = base_data(translations=False)
    data["references"]["bom"] = changes.pop("pins", {"EX-1001": "A"})
    data.update(changes)
    return Document.model_validate(data)


# --- the seed data -------------------------------------------------------------------------------


def test_the_seed_parts_data_loads_without_problems():
    lib, problems = PartsLibrary.load(PARTS_DIR)
    assert [p.errors for p in problems if p.errors] == []
    assert len(problems) == 1 + len(list((PARTS_DIR / "bom").glob("*.yaml")))
    assert lib.current("EX-1001").revision == "B"
    assert [b.revision for b in lib.revisions("EX-2001")] == ["A", "B"]


@pytest.mark.parametrize("path", SEED_FILES, ids=lambda p: p.name)
def test_every_seed_document_links_cleanly_to_the_parts_data(path):
    lib, _ = PartsLibrary.load(PARTS_DIR)
    assert document_problems(load_document(path), lib) == ([], [])


def test_the_seed_ring_bom_lists_its_consumables_by_operation():
    lib, _ = PartsLibrary.load(PARTS_DIR)
    ops = {line.operation for line in lib.current("EX-1001").lines}
    assert {10, 40} <= ops
    assert {line.operation for line in lib.current("EX-2001").lines} >= {60}
    assert all(p.part_no.startswith("EX-") for p in lib.master.parts)


# --- file and cross-file integrity ---------------------------------------------------------------


def test_a_part_number_may_appear_once_in_the_master():
    with pytest.raises(ValidationError, match="part numbers must be unique: EX-1"):
        PartMaster.model_validate({"parts": [part("EX-1"), part("EX-1")]})


@pytest.mark.parametrize(
    ("lines", "message"),
    [
        ([{"component": "EX-1", "qty": 1, "uom": "ea", "operation": 10}], "itself"),
        (
            [
                {"component": "EX-2", "qty": 1, "uom": "ea", "operation": 10},
                {"component": "EX-2", "qty": 2, "uom": "ea", "operation": 10},
            ],
            "listed twice for operation 10",
        ),
        ([{"component": "EX-2", "qty": 0, "uom": "ea", "operation": 10}], "greater than 0"),
        ([{"component": "EX-2", "qty": 1, "uom": "ea", "operation": -1}], "greater than or equal"),
        ([{"component": "EX-2", "qty": 1, "uom": "e a", "operation": 10}], "pattern"),
        ([], "at least 1 item"),
    ],
)
def test_bom_integrity_rules(lines, message):
    data = {"part_no": "EX-1", "revision": "A", "effective": "2026-01-05", "lines": lines}
    with pytest.raises(ValidationError, match=message):
        Bom.model_validate(data)


def test_a_component_missing_from_the_part_master_is_reported():
    lib = library(bom("EX-1001", "A", ("EX-7777", 40)))
    assert any("EX-7777 is not in the part master" in m for _, m in lib.cross_file_problems())


def test_a_parent_missing_from_the_part_master_is_reported():
    lib = library(bom("EX-5555", "A", ("EX-9001", 40)))
    assert any("EX-5555 is not in the part master" in m for _, m in lib.cross_file_problems())


def test_a_bill_of_material_cycle_is_reported():
    lib = library(
        bom("EX-1001", "A", ("EX-9001", 10)),
        bom("EX-9001", "A", ("EX-9002", 10)),
        bom("EX-9002", "A", ("EX-1001", 10)),
    )
    (_, message), *_ = lib.cross_file_problems()
    assert "cycle" in message and message.count("EX-1001") == 2


def test_a_superseded_revision_does_not_make_a_cycle():
    old = bom("EX-9001", "A", ("EX-1001", 10))
    new = bom("EX-9001", "B", ("EX-9002", 10))
    lib = library(bom("EX-1001", "A", ("EX-9001", 10)), old, new)
    assert lib.cross_file_problems() == []


def test_loading_reports_bad_files_without_raising(tmp_path):
    shutil.copytree(PARTS_DIR, tmp_path / "parts")
    root = tmp_path / "parts"
    (root / "bom" / "EX-1002.rev-A.yaml").write_text("part_no: [unclosed\n", encoding="utf-8")
    shutil.copy(root / "bom" / "EX-1003.rev-A.yaml", root / "bom" / "EX-1003.rev-C.yaml")
    _, problems = PartsLibrary.load(root)
    messages = [e for p in problems for e in p.errors]
    assert any("cannot read YAML" in m for m in messages)
    assert any("file name should be EX-1003.rev-A.yaml" in m for m in messages)


def test_a_directory_without_a_part_master_is_reported(tmp_path):
    _, problems = PartsLibrary.load(tmp_path)
    assert problems[0].errors == ["parts.yaml not found"]


# --- a document's links to the parts data --------------------------------------------------------


def test_a_part_that_is_not_in_the_master_is_an_error():
    errors, _ = document_problems(document(pins={}), library(parts=("EX-9001",)))
    assert errors == ["part_numbers: EX-1001 is not in the part master"]


def test_a_part_with_bom_lines_at_the_operation_must_be_pinned():
    lib = library(bom("EX-1001", "A", ("EX-9001", 40)))
    errors, _ = document_problems(document(pins={}), lib)
    assert any("pin the BOM revision" in e for e in errors)


def test_a_part_with_no_bom_lines_at_the_operation_need_not_be_pinned():
    lib = library(bom("EX-1001", "A", ("EX-9001", 90)))
    assert document_problems(document(pins={}), lib) == ([], [])


def test_a_pin_to_a_bom_revision_that_does_not_exist_is_an_error():
    lib = library(bom("EX-1001", "A", ("EX-9001", 40)))
    errors, _ = document_problems(document(pins={"EX-1001": "C"}), lib)
    assert errors == ["references.bom[EX-1001]: BOM revision C does not exist"]


def test_a_pin_behind_the_current_bom_is_a_warning_on_a_live_document_only():
    lib = library(bom("EX-1001", "A", ("EX-9001", 40)), bom("EX-1001", "B", ("EX-9001", 40)))
    errors, warnings = document_problems(document(), lib)
    assert errors == [] and warnings == [
        "references.bom[EX-1001]: pinned to BOM revision A, current is B"
    ]
    assert document_problems(document(status=Status.OBSOLETE.value), lib) == ([], [])


def test_a_pin_whose_revision_has_no_lines_at_the_operation_is_a_warning():
    lib = library(bom("EX-1001", "A", ("EX-9001", 90)))
    errors, warnings = document_problems(document(), lib)
    assert errors == [] and "has no lines at operation 40" in warnings[0]


# --- materials at an operation -------------------------------------------------------------------


def test_materials_come_from_the_pinned_revision_not_the_current_one():
    lib = library(bom("EX-1001", "A", ("EX-9001", 40)), bom("EX-1001", "B", ("EX-9002", 40)))
    (mat,) = materials_for(document(pins={"EX-1001": "A"}), lib)
    assert [line.component for line in mat.lines] == ["EX-9001"] and mat.bom_revision == "A"
    (mat,) = materials_for(document(pins={"EX-1001": "B"}), lib)
    assert [line.component for line in mat.lines] == ["EX-9002"]


def test_materials_include_only_lines_at_the_documents_operation():
    lib = library(bom("EX-1001", "A", ("EX-9001", 40), ("EX-9002", 60)))
    (mat,) = materials_for(document(), lib)
    assert [line.component for line in mat.lines] == ["EX-9001"]


def test_an_unpinned_document_lists_no_materials():
    lib = library(bom("EX-1001", "A", ("EX-9001", 40)))
    assert materials_for(document(pins={}), lib) == []


def test_the_seed_assembly_sheet_lists_its_components():
    lib, _ = PartsLibrary.load(PARTS_DIR)
    mats = {
        m.part_no: m for m in materials_for(load_document(SEED_DIR / "SW-ASM-010.rev-D.yaml"), lib)
    }
    assert {line.component for line in mats["EX-2001"].lines} >= {"EX-1001", "EX-1002", "EX-9202"}
    assert "EX-9203" in {line.component for line in mats["EX-2002"].lines}


# --- where-used ----------------------------------------------------------------------------------


def test_where_used_looks_only_at_the_current_bom_revision():
    old = bom("EX-9001", "A", ("EX-1001", 10))
    new = bom("EX-9001", "B", ("EX-9002", 10))
    lib = library(bom("EX-1001", "A", ("EX-9002", 40)), old, new)
    assert lib.where_used("EX-1001") == []
    assert [u.parent for u in lib.where_used("EX-9002")] == ["EX-1001", "EX-9001"]


def test_where_used_connects_a_ring_to_the_assembly_that_consumes_it():
    lib, _ = PartsLibrary.load(PARTS_DIR)
    result = where_used("EX-1001", lib, DocumentLibrary(SEED_DIR))
    assert {d.doc_id for d in result.as_part} == {
        "SW-TRN-010",
        "SW-GRD-010",
        "SW-LAP-010",
        "SW-MET-010",
    }
    parents = {use.parent: [d.doc_id for d in docs] for use, docs in result.as_component}
    assert parents == {"EX-2001": ["SW-ASM-010"], "EX-2002": ["SW-ASM-010"]}


def test_where_used_follows_a_seal_into_the_package_it_is_packed_in():
    lib, _ = PartsLibrary.load(PARTS_DIR)
    result = where_used("EX-2001", lib, DocumentLibrary(SEED_DIR))
    ((use, docs),) = result.as_component
    assert (use.parent, use.line.operation) == ("EX-3001", 80)
    assert [d.doc_id for d in docs] == ["SW-PKG-010"]


# --- the command line ----------------------------------------------------------------------------

PATHS = ["--documents", str(SEED_DIR), "--parts", str(PARTS_DIR)]


def test_sw_bom_prints_the_materials_of_a_released_document(capsys):
    assert main(["bom", "SW-ASM-010", *PATHS]) == 0
    out = capsys.readouterr().out
    assert out.startswith("SW-ASM-010 rev D: operation 60")
    assert "EX-2001 Cartridge seal, type A  [BOM rev B]" in out
    assert "EX-9202" in out


def test_sw_bom_as_json_and_for_a_document_without_materials(capsys):
    assert main(["bom", "SW-LAP-010", *PATHS, "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["operation"] == 40
    assert {m["part_no"] for m in data["materials"]} == {"EX-1001", "EX-1002"}
    assert main(["bom", "SW-GRD-010", *PATHS]) == 0
    assert "no materials are consumed" in capsys.readouterr().out


def test_sw_bom_rejects_an_unknown_document(capsys):
    assert main(["bom", "SW-ZZZ-999", *PATHS]) == 1
    assert "no released document with that ID" in capsys.readouterr().err


def test_sw_where_used_prints_documents_and_parents(capsys):
    assert main(["where-used", "EX-1001", *PATHS]) == 0
    out = capsys.readouterr().out
    assert "SW-LAP-010 rev C  op 40" in out
    assert "EX-2001 (BOM rev B)  op 60  1 ea" in out
    assert "-> SW-ASM-010 rev D" in out
    assert main(["where-used", "EX-1001", *PATHS, "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert {u["parent"] for u in data["used_as_component_in"]} == {"EX-2001", "EX-2002"}


def test_sw_validate_with_parts_passes_on_the_seed_data(capsys):
    args = ["validate", str(SEED_DIR), "--parts", str(PARTS_DIR), "--strict"]
    assert main(args) == 0
    out = capsys.readouterr().out
    assert "9 document file(s), 0 failing" in out and "9 parts file(s) checked" in out


def test_sw_validate_fails_when_a_pin_is_dropped(tmp_path, capsys):
    doc = load_document(SEED_DIR / "SW-LAP-010.rev-C.yaml")
    data = deepcopy(doc.model_dump(mode="json", exclude_none=True))
    data["references"]["bom"] = {}
    (tmp_path / "SW-LAP-010.rev-C.yaml").write_text(
        yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8"
    )
    assert main(["validate", str(tmp_path), "--parts", str(PARTS_DIR)]) == 1
    assert "pin the BOM revision" in capsys.readouterr().out


def test_sw_validate_flags_a_stale_pin_only_under_strict(tmp_path, capsys):
    doc = load_document(SEED_DIR / "SW-LAP-010.rev-C.yaml")
    doc.references.bom["EX-1001"] = "A"
    write_document(doc, tmp_path / "SW-LAP-010.rev-C.yaml")
    args = ["validate", str(tmp_path), "--parts", str(PARTS_DIR)]
    assert main(args) == 0
    assert "pinned to BOM revision A, current is B" in capsys.readouterr().out
    assert main([*args, "--strict"]) == 1
    capsys.readouterr()
