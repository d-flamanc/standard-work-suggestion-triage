"""Rendering: every seed document, every language, both formats, and the escaping rules."""

from __future__ import annotations

import re

import pytest

from standard_work.models import Document
from standard_work.render import build_sheet, render_html, render_markdown
from standard_work.yamlio import load_document
from tests.builders import base_data
from tests.paths import SEED_DIR

SEED_FILES = sorted(SEED_DIR.glob("*.yaml"))


def _languages(doc: Document) -> list[str]:
    return ["en", *sorted(doc.translations)]


@pytest.mark.parametrize("path", SEED_FILES, ids=lambda p: p.name)
def test_every_document_renders_in_every_language_and_format(path):
    doc = load_document(path)
    for lang in _languages(doc):
        md = render_markdown(doc, lang)
        html = render_html(doc, lang)
        assert doc.doc_id in md and doc.doc_id in html
        assert md.count("\n| ") >= len(doc.steps)
        assert html.count("<tr") >= len(doc.steps)
        assert "{{" not in md and "{%" not in md
        assert "{{" not in html and "{%" not in html


def test_markdown_blocks_are_separated_by_blank_lines():
    md = render_markdown(load_document(SEED_DIR / "SW-LAP-010.rev-C.yaml"))
    assert "\n\n## Steps\n" in md
    assert "\n\n## Revision history\n" in md
    assert not re.search(r"[^\n]\n## ", md)


def test_sheet_shows_the_check_and_the_cycle_time():
    md = render_markdown(load_document(SEED_DIR / "SW-LAP-010.rev-C.yaml"))
    assert "**Characteristic:** face flatness" in md
    assert "**Gauge:** GA-0457" in md
    assert "**Frequency:** every 5th ring" in md
    assert "**Gauges:**<br>" in md and "GA-0457 optical flat (check)" in md
    assert "Operator cycle time** | 92 s (fits within takt)" in md
    assert "Quality · KC" in md


def test_spanish_sheet_uses_the_translation_and_falls_back_field_by_field():
    doc = load_document(SEED_DIR / "SW-LAP-010.rev-C.yaml")
    md = render_markdown(doc, "es")
    assert doc.translations["es"].title in md
    assert "Paso importante" in md
    assert "Operator cycle time" not in md


def test_a_language_without_a_translation_is_an_error():
    doc = Document.model_validate(base_data())
    with pytest.raises(ValueError, match="no 'fr' translation"):
        render_markdown(doc, "fr")
    with pytest.raises(ValueError, match="no 'fr' translation"):
        build_sheet(doc, "fr")


def test_html_escapes_document_text():
    data = base_data()
    data["translations"] = {}
    data["title"] = "<script>alert(1)</script> & more"
    data["steps"][0]["what"] = '<img src=x onerror="boom()">'
    html = render_html(Document.model_validate(data))
    assert "<script>alert" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt; &amp; more" in html
    assert "<img src=x" not in html


def test_markdown_table_cells_escape_pipes_and_newlines():
    data = base_data()
    data["translations"] = {}
    data["steps"][0]["what"] = "Load | seat\nthe part"
    md = render_markdown(Document.model_validate(data))
    assert "Load \\| seat<br>the part" in md


def test_image_urls_take_the_image_base_with_or_without_a_trailing_slash():
    doc = load_document(SEED_DIR / "SW-LAP-010.rev-C.yaml")
    plain = render_html(doc)
    assert 'src="img/sw-lap-010/s06-1.svg"' in plain
    assert 'src="img/tools/ga-0457.svg"' in plain
    for base in ("/assets/", "/assets"):
        html = render_html(doc, image_base=base)
        assert 'src="/assets/img/sw-lap-010/s06-1.svg"' in html
        assert 'src="/assets/img/tools/ga-0457.svg"' in html
        md = render_markdown(doc, image_base=base)
        assert 'src="/assets/img/sw-lap-010/s06-1.svg"' in md


def test_step_pictures_sit_inside_the_step_and_tools_get_their_own_column():
    doc = load_document(SEED_DIR / "SW-LAP-010.rev-C.yaml")
    html = render_html(doc)
    assert "Tools / gauges</th>" in html
    assert "<h2>Pictures" not in html and 'class="catalog"' not in html
    assert html.count('class="pics"') == sum(1 for s in doc.steps if s.images)
    step_six = next(s for s in doc.steps if s.n == 6)
    assert len(step_six.images) == 3
    assert all(f'src="{i.src}"' in html for i in step_six.images)
    assert 'class="chip gauge"' in html
    assert html.count('class="thumb"') == sum(len(s.tools) + len(s.all_gauges) for s in doc.steps)


def test_the_sheet_links_the_bill_of_materials_instead_of_listing_it():
    doc = load_document(SEED_DIR / "SW-LAP-010.rev-C.yaml")
    for text in (render_markdown(doc), render_html(doc)):
        assert "Bill of materials" in text and "BM-118" in text
        assert "Materials" not in text and "Component" not in text
    assert "Lista de materiales" in render_markdown(doc, "es")


def test_a_tool_without_a_photo_shows_a_placeholder_not_a_broken_image():
    html = render_html(Document.model_validate(base_data()))
    assert 'class="nophoto"' in html
    assert 'src="None' not in html and 'src=""' not in html


def test_the_spanish_sheet_uses_translated_captions_and_tool_names():
    doc = Document.model_validate(base_data())
    es, en = render_markdown(doc, "es"), render_markdown(doc, "en")
    assert "Coloque el plano sobre la cara" in es and "Place the flat on the face" not in es
    assert "portapieza" in es and "part carrier" not in es
    assert "Place the flat on the face" in en and "portapieza" not in en
    # tools without a translated name keep the English one
    assert "dispenser" in es


def test_a_cycle_time_over_takt_is_flagged_on_the_sheet():
    data = base_data()
    data["translations"] = {}
    data["takt_s"] = 20
    md = render_markdown(Document.model_validate(data))
    assert "EXCEEDS takt" in md
