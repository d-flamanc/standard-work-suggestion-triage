"""The ``sw`` command line."""

from __future__ import annotations

import json

import pytest

from standard_work.cli import main
from standard_work.models import Document
from standard_work.yamlio import write_document
from tests.builders import base_data, base_doc
from tests.paths import INVALID_DIR, SEED_DIR


@pytest.fixture
def pair(tmp_path):
    """A base document and a proposal that swaps the check gauge, as files."""
    data = base_data(translations=False)
    data["steps"][2]["check"]["gauge"] = "GA-0460"
    base_file, proposed_file = tmp_path / "base.yaml", tmp_path / "proposed.yaml"
    write_document(base_doc(translations=False), base_file)
    write_document(Document.model_validate(data), proposed_file)
    return str(base_file), str(proposed_file)


def test_diff_lists_each_touched_path_with_its_class(pair, capsys):
    assert main(["diff", *pair]) == 0
    out = capsys.readouterr().out
    assert "changed    quality_critical  steps[S03].check.gauge" in out
    assert "1 touched field path(s)" in out


def test_diff_as_json(pair, capsys):
    assert main(["diff", *pair, "--json"]) == 0
    (change,) = json.loads(capsys.readouterr().out)
    assert (change["path"], change["before"], change["after"]) == (
        "steps[S03].check.gauge",
        "GA-0457",
        "GA-0460",
    )


def test_classify_prints_class_approvers_trial_and_references(pair, capsys):
    assert main(["classify", *pair, "--model-class", "minor"]) == 0
    out = capsys.readouterr().out
    assert "class:        quality_critical" in out
    assert "code raised the model's class" in out
    assert "approvers:    process_engineer, quality_engineer" in out
    assert "trial:        required before release" in out
    assert "update:       control_plan CP-118" in out


def test_classify_as_json(pair, capsys):
    assert main(["classify", *pair, "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["final_class"] == "quality_critical" and data["raised_by_code"] is False


def test_classify_rejects_an_unknown_model_class(pair, capsys):
    assert main(["classify", *pair, "--model-class", "catastrophic"]) == 1
    assert "unknown change class" in capsys.readouterr().err


def test_urgent_reports_matches(capsys):
    assert main(["urgent", "the guard is missing on the lap plate"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("URGENT") and "guard-missing" in out
    assert main(["urgent", "reword step 3"]) == 0
    assert capsys.readouterr().out.strip() == "not urgent"


def test_validate_passes_on_the_seed_documents(capsys):
    assert main(["validate", str(SEED_DIR), "--check-assets", str(SEED_DIR), "--strict"]) == 0
    out = capsys.readouterr().out
    assert "9 document file(s), 0 failing" in out


def test_validate_fails_on_the_invalid_examples(capsys):
    assert main(["validate", str(INVALID_DIR)]) == 1
    out = capsys.readouterr().out
    assert out.count("FAIL") == len(list(INVALID_DIR.glob("*.yaml")))


def test_validate_with_nothing_to_validate_fails(tmp_path, capsys):
    assert main(["validate", str(tmp_path)]) == 1
    assert "no YAML documents found" in capsys.readouterr().err


def test_render_one_file_to_stdout(capsys):
    assert main(["render", str(SEED_DIR / "SW-LAP-010.rev-C.yaml")]) == 0
    assert capsys.readouterr().out.startswith("# SW-LAP-010 · Revision C")


def test_render_several_outputs_needs_an_output_directory(capsys):
    assert main(["render", str(SEED_DIR)]) == 2
    assert "needs --out DIR" in capsys.readouterr().err


def test_render_everything_to_a_directory(tmp_path, capsys):
    assert (
        main(["render", str(SEED_DIR), "--format", "both", "--lang", "all", "--out", str(tmp_path)])
        == 0
    )
    names = {p.name for p in tmp_path.iterdir()}
    assert "SW-LAP-010.rev-C.md" in names
    assert "SW-LAP-010.rev-C.es.html" in names
    assert "SW-ASM-010.rev-D.es.md" in names
    capsys.readouterr()


def test_render_reports_a_missing_translation_as_an_error(capsys):
    assert main(["render", str(SEED_DIR / "SW-TRN-010.rev-B.yaml"), "--lang", "es"]) == 1
    assert "no 'es' translation" in capsys.readouterr().err


def test_schema_check_passes_and_prints(capsys):
    assert main(["schema", "--check"]) == 0
    capsys.readouterr()
    assert main(["schema"]) == 0
    assert '"$schema": "https://json-schema.org/draft/2020-12/schema"' in capsys.readouterr().out
