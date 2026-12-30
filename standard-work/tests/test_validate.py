"""Validation: seed documents, invalid examples, integrity and lint rules, cross-file rules."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from standard_work.models import Status
from standard_work.schema import SCHEMA_PATH, json_schema, schema_text
from standard_work.validate import validate_data, validate_file, validate_paths
from standard_work.yamlio import document_to_plain, load_document, write_document
from tests.builders import base_data
from tests.paths import INVALID_DIR, SEED_DIR

SEED_FILES = sorted(SEED_DIR.glob("*.yaml"))
INVALID_FILES = sorted(INVALID_DIR.glob("*.yaml"))


def _expected(path: Path) -> str:
    first = path.read_text(encoding="utf-8").splitlines()[0]
    assert first.startswith("# expect: "), f"{path.name} must start with '# expect: <message>'"
    return first.removeprefix("# expect: ")


def test_there_are_eight_documents_across_at_least_five_areas():
    docs = [load_document(p) for p in SEED_FILES]
    assert len({d.doc_id for d in docs}) == 8
    assert len({d.area for d in docs}) >= 5


@pytest.mark.parametrize("path", SEED_FILES, ids=lambda p: p.name)
def test_every_seed_document_is_valid_and_clean(path):
    report = validate_file(path, asset_root=SEED_DIR)
    assert report.errors == []
    assert report.warnings == []


def test_seed_data_is_synthetic():
    for path in SEED_FILES:
        doc = load_document(path)
        assert all(p.startswith("EX-") for p in doc.part_numbers), path.name


@pytest.mark.parametrize("path", INVALID_FILES, ids=lambda p: p.name)
def test_every_invalid_example_is_rejected_for_the_intended_reason(path):
    report = validate_file(path)
    assert not report.ok
    assert any(_expected(path) in e for e in report.errors), report.errors


def test_there_are_invalid_examples():
    assert len(INVALID_FILES) >= 10


INTEGRITY_CASES = [
    (
        "duplicate hazards",
        lambda d: d["hazards"].append("pinch point at press"),
        "hazards: entries must be unique",
    ),
    (
        "history later than the document",
        lambda d: d["history"].append({"rev": "D", "date": "2026-12-01", "change": "x"}),
        "later than the document revision",
    ),
    (
        "history revision repeated",
        lambda d: d["history"].append({"rev": "A", "date": "2026-12-01", "change": "x"}),
        "each revision may appear once",
    ),
    (
        "translation of an unknown step",
        lambda d: d["translations"]["es"]["steps"].append({"step": "S99", "what": "x"}),
        "unknown step S99",
    ),
    (
        "translation of a step twice",
        lambda d: d["translations"]["es"]["steps"].append({"step": "S01", "what": "x"}),
        "translated twice",
    ),
    (
        "translation into English",
        lambda d: d["translations"].update(en={"title": "x"}),
        "the document itself is the English text",
    ),
    (
        "translated hazards of the wrong length",
        lambda d: d["translations"]["es"]["hazards"].append("x"),
        "hazards: expected 1 entries",
    ),
    (
        "duplicate tool ids",
        lambda d: d["tools"].append({"id": "FX-221", "name": "again"}),
        "tool ids must be unique",
    ),
    (
        "check gauge that is not a tool",
        lambda d: d["steps"][2]["check"].update(gauge="GA-9999"),
        "GA-9999 is not a gauge tool",
    ),
    (
        "step gauge listed under tools",
        lambda d: d["steps"][0].update(tools=["GA-0457"]),
        "GA-0457 is a gauge; list it under gauges",
    ),
    (
        "step tool listed under gauges",
        lambda d: d["steps"][2].update(gauges=["FX-221"]),
        "FX-221 is not a gauge; list it under tools",
    ),
    (
        "step tool that is not in the catalog",
        lambda d: d["steps"][0].update(tools=["FX-999"]),
        "FX-999 is not listed in tools",
    ),
    (
        "step tool listed twice",
        lambda d: d["steps"][0].update(tools=["FX-221", "FX-221"]),
        "steps[S01].tools: entries must be unique",
    ),
    (
        "same picture listed twice",
        lambda d: d["steps"][2]["images"].append(dict(d["steps"][2]["images"][0])),
        "the same picture is listed twice",
    ),
    (
        "picture path that climbs out of the folder",
        lambda d: d["steps"][2]["images"][0].update(src="../secret/a.jpg"),
        "String should match pattern",
    ),
    (
        "picture that is a web address",
        lambda d: d["steps"][2]["images"][0].update(src="https://x.example/a.jpg"),
        "String should match pattern",
    ),
    (
        "picture with an absolute path",
        lambda d: d["steps"][2]["images"][0].update(src="/etc/a.png"),
        "String should match pattern",
    ),
    (
        "picture that is not an image file",
        lambda d: d["steps"][2]["images"][0].update(src="img/a.exe"),
        "String should match pattern",
    ),
    (
        "picture without a caption",
        lambda d: d["steps"][2]["images"][0].update(caption=" "),
        "String should have at least 1 character",
    ),
    (
        "tool photo that climbs out of the folder",
        lambda d: d["tools"][0].update(image="img/../a.jpg"),
        "String should match pattern",
    ),
    (
        "BOM pin for a part the document does not cover",
        lambda d: d["references"]["bom"].update({"EX-9999": "A"}),
        "references.bom: EX-9999 is not in part_numbers",
    ),
    (
        "BOM pin with a lowercase revision",
        lambda d: d["references"]["bom"].update({"EX-1001": "b"}),
        "String should match pattern",
    ),
    (
        "translated tool name for an unknown tool",
        lambda d: d["translations"]["es"]["tools"].update({"FX-999": "x"}),
        "tools: unknown tool FX-999",
    ),
    (
        "translated captions of the wrong length",
        lambda d: d["translations"]["es"]["steps"][1]["captions"].pop(),
        "captions: expected 2 entries",
    ),
    ("duplicate step ids", lambda d: d["steps"][1].update(id="S01"), "step ids must be unique"),
    ("no part numbers", lambda d: d.update(part_numbers=[]), "at least 1 item"),
    ("lowercase revision", lambda d: d.update(revision="c"), "String should match pattern"),
    (
        "owner role outside the approver roles",
        lambda d: d.update(owner_role="plant_manager"),
        "Input should be",
    ),
    ("negative standard WIP", lambda d: d.update(standard_wip=-1), "greater than or equal to 0"),
]


@pytest.mark.parametrize(
    ("name", "mutate", "message"), INTEGRITY_CASES, ids=[c[0] for c in INTEGRITY_CASES]
)
def test_integrity_rules_reject(name, mutate, message):
    data = base_data()
    mutate(data)
    report = validate_data(data)
    assert not report.ok
    assert any(message in e for e in report.errors), report.errors


def test_the_base_document_used_by_the_rule_tests_is_valid():
    report = validate_data(base_data())
    assert report.ok, report.errors


LINT_CASES = [
    ("cycle time over takt", lambda d: d.update(takt_s=20), "exceeds takt 20 s"),
    (
        "kc on a technique key point",
        lambda d: d["steps"][0]["key_points"][0].update(kc=True),
        "kc is set on a technique key point",
    ),
    (
        "step with no key points",
        lambda d: d["steps"][3].update(key_points=[]),
        "steps[S04]: no key points",
    ),
    (
        "tool no step uses",
        lambda d: d["tools"].append({"id": "TL-099", "name": "brush"}),
        "tools: tool TL-099 is not used by any step",
    ),
    (
        "gauge no step uses",
        lambda d: None,
        "tools: gauge GA-0460 is not used by any step",
    ),
    ("incomplete translation", lambda d: None, "steps not translated: S02, S04"),
    ("steps not numbered from 1", lambda d: d["steps"][3].update(n=7), "not numbered 1..N"),
    (
        "revision missing from history",
        lambda d: d.update(history=d["history"][:1]),
        "no entry for revision C",
    ),
    ("step with zero time", lambda d: d["steps"][3].update(time_s={"manual": 0}), "time is zero"),
]


@pytest.mark.parametrize(("name", "mutate", "message"), LINT_CASES, ids=[c[0] for c in LINT_CASES])
def test_lint_warns_without_failing(name, mutate, message):
    data = base_data()
    mutate(data)
    report = validate_data(data)
    assert report.ok, report.errors
    assert any(message in w for w in report.warnings), report.warnings


def test_a_duplicate_revision_file_is_an_error(tmp_path):
    for sub in ("one", "two"):
        (tmp_path / sub).mkdir()
        shutil.copy(SEED_DIR / "SW-LAP-010.rev-C.yaml", tmp_path / sub)
    reports = validate_paths([tmp_path])
    assert any("is also in" in e for r in reports for e in r.errors)


def test_two_released_revisions_of_one_document_are_an_error(tmp_path):
    shutil.copy(SEED_DIR / "SW-LAP-010.rev-C.yaml", tmp_path)
    older = load_document(SEED_DIR / "SW-LAP-010.rev-B.yaml")
    older.status = Status.RELEASED
    write_document(older, tmp_path / "SW-LAP-010.rev-B.yaml")
    reports = validate_paths([tmp_path])
    assert sum("more than one released revision" in e for r in reports for e in r.errors) == 2


def test_file_name_must_match_document_and_revision(tmp_path):
    target = tmp_path / "lap.yaml"
    shutil.copy(SEED_DIR / "SW-LAP-010.rev-C.yaml", target)
    assert "file name should be SW-LAP-010.rev-C.yaml" in validate_file(target).errors


def test_missing_pictures_and_tool_photos_are_reported_when_assets_are_checked(tmp_path):
    report = validate_file(SEED_DIR / "SW-LAP-010.rev-C.yaml", asset_root=tmp_path)
    assert any("steps[S01].images[img/sw-lap-010/s01-1.svg]: not found" in e for e in report.errors)
    assert any("tools[FX-221].image: img/tools/fx-221.svg not found" in e for e in report.errors)


def test_checking_assets_passes_when_every_picture_is_present():
    report = validate_file(SEED_DIR / "SW-LAP-010.rev-C.yaml", asset_root=SEED_DIR)
    assert report.errors == []


def test_non_mapping_and_unparseable_files_are_reported(tmp_path):
    (tmp_path / "list.yaml").write_text("- a\n- b\n", encoding="utf-8")
    (tmp_path / "broken.yaml").write_text("key: [unclosed\n", encoding="utf-8")
    assert validate_file(tmp_path / "list.yaml").errors == ["the file must hold one YAML mapping"]
    assert validate_file(tmp_path / "broken.yaml").errors[0].startswith("cannot read YAML")


def test_committed_json_schema_matches_the_models():
    assert SCHEMA_PATH.read_text(encoding="utf-8") == schema_text()


def test_published_schema_accepts_seed_data_and_rejects_unknown_fields():
    validator = Draft202012Validator(json_schema())
    for path in SEED_FILES:
        instance = json.loads(json.dumps(document_to_plain(load_document(path)), default=str))
        assert validator.is_valid(instance), path.name
    instance["shift"] = "nights"
    assert not validator.is_valid(instance)
