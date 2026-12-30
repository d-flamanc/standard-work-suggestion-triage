"""The ``sw`` command line."""

from __future__ import annotations

from standard_work.cli import main
from tests.paths import INVALID_DIR, SEED_DIR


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
