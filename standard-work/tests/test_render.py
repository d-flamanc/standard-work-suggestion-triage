"""Rendering: every seed document, both formats, and the escaping rules."""

from __future__ import annotations

import re

import pytest

from standard_work.models import Document
from standard_work.render import render_html, render_markdown
from standard_work.yamlio import load_document
from tests.builders import base_data
from tests.paths import SEED_DIR

SEED_FILES = sorted(SEED_DIR.glob("*.yaml"))


@pytest.mark.parametrize("path", SEED_FILES, ids=lambda p: p.name)
def test_every_document_renders_in_both_formats(path):
    doc = load_document(path)
    md = render_markdown(doc)
    html = render_html(doc)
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


def test_the_top_is_the_title_above_one_row_of_identifying_fields():
    doc = load_document(SEED_DIR / "SW-LAP-010.rev-C.yaml")
    md = render_markdown(doc)
    assert md.startswith(
        "# Flat lap and inspect seal rings\n\n"
        "| Document | Revision | Status | Effective | Area | Cell | Operation | Owner role "
        "| Takt | Standard WIP |\n"
        "|---|---|---|---|---|---|---|---|---|---|\n"
        "| SW-LAP-010 | C | released | 2026-11-02 | Finishing | Lapping 2 | 40 "
        "| process_engineer | 95 s | 4 |\n\n"
        "**PPE:** safety glasses; cut-resistant gloves\n"
    )
    html = render_html(doc)
    head = re.findall(r"<th>([^<]*)</th>", html.split("</thead>")[0])
    assert head == [
        "Document",
        "Revision",
        "Status",
        "Effective",
        "Area",
        "Cell",
        "Operation",
        "Owner role",
        "Takt",
        "Standard WIP",
    ]
    assert html.index("<h1>Flat lap and inspect seal rings</h1>") < html.index(
        '<table class="doc">'
    )


def test_part_numbers_are_listed_under_references_not_at_the_top():
    doc = load_document(SEED_DIR / "SW-LAP-010.rev-C.yaml")
    md = render_markdown(doc)
    refs = "**References:** Part numbers EX-1001, EX-1002; PFMEA PF-118; Control plan CP-118;"
    assert refs in md
    assert md.count("EX-1001, EX-1002") == 1
    html = render_html(doc)
    assert html.count("EX-1001, EX-1002") == 1
    assert html.index("EX-1001, EX-1002") > html.index("<strong>References:</strong>")


def test_hazards_are_split_into_high_energy_and_low_energy():
    doc = load_document(SEED_DIR / "SW-LAP-010.rev-C.yaml")
    md = render_markdown(doc)
    assert (
        "**High energy:** pinch point at lap plate (mechanical)\n\n**Low energy:** slurry splash\n"
        in md
    )
    assert "Hazards" not in md
    html = render_html(doc)
    boxes = re.findall(
        r'<div class="(high|low)">\s*<h2>([^<]*)</h2>\s*<ul><li>([^<]*?)'
        r"(?: <small>\(([^)]*)\)</small>)?</li>",
        html,
    )
    assert boxes == [
        ("high", "High energy", "pinch point at lap plate", "Mechanical"),
        ("low", "Low energy", "slurry splash", ""),
    ]
    assert "<h2>Hazards</h2>" not in html


def test_a_step_shows_its_extra_ppe_and_the_document_it_refers_to():
    doc = load_document(SEED_DIR / "SW-LAP-010.rev-C.yaml")
    md = render_markdown(doc)
    assert "Unload and rinse the rings<br>**Extra PPE:** chemical-resistant gloves" in md
    assert "Check the slurry flow rate<br>**See:** Part routing" in md
    html = render_html(doc)
    assert (
        '<span class="extra"><strong>Extra PPE:</strong> chemical-resistant gloves</span>' in html
    )
    assert '<span class="extra"><strong>See:</strong> SOP-118</span>' in html
    plain = render_html(Document.model_validate(base_data()))
    assert 'class="extra"' not in plain


def test_an_empty_energy_list_prints_none():
    doc = load_document(SEED_DIR / "SW-PKG-010.rev-A.yaml")
    assert "**High energy:** None\n" in render_markdown(doc)
    assert re.search(r'<div class="high">\s*<h2>High energy</h2>\s*None', render_html(doc))


def test_sheet_shows_the_check_and_the_cycle_time():
    md = render_markdown(load_document(SEED_DIR / "SW-LAP-010.rev-C.yaml"))
    assert "**Characteristic:** face flatness" in md
    assert "**Gauge:** GA-0457" in md
    assert "**Frequency:** every 5th ring" in md
    assert "**Gauges:**<br>" in md and "GA-0457 optical flat (check)" in md
    assert "**Cycle time** (manual + walk): 92 s against takt 95 s (fits within takt)." in md
    assert "Quality · KC" in md


def test_html_escapes_document_text():
    data = base_data()
    data["title"] = "<script>alert(1)</script> & more"
    data["steps"][0]["what"] = '<img src=x onerror="boom()">'
    html = render_html(Document.model_validate(data))
    assert "<script>alert" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt; &amp; more" in html
    assert "<img src=x" not in html


def test_markdown_table_cells_escape_pipes_and_newlines():
    data = base_data()
    data["steps"][0]["what"] = "Load | seat\nthe part"
    md = render_markdown(Document.model_validate(data))
    assert "Load \\| seat<br>the part" in md


def test_image_urls_take_the_image_base_with_or_without_a_trailing_slash():
    doc = load_document(SEED_DIR / "SW-LAP-010.rev-C.yaml")
    plain = render_html(doc)
    assert 'src="img/sw-lap-010/s08-1.svg"' in plain
    assert 'src="img/tools/ga-0457.svg"' in plain
    for base in ("/assets/", "/assets"):
        html = render_html(doc, image_base=base)
        assert 'src="/assets/img/sw-lap-010/s08-1.svg"' in html
        assert 'src="/assets/img/tools/ga-0457.svg"' in html
        md = render_markdown(doc, image_base=base)
        assert 'src="/assets/img/sw-lap-010/s08-1.svg"' in md


def test_step_pictures_sit_inside_the_step_and_tools_get_their_own_column():
    doc = load_document(SEED_DIR / "SW-LAP-010.rev-C.yaml")
    html = render_html(doc)
    assert "Tools / gauges</th>" in html
    assert "<h2>Pictures" not in html and 'class="catalog"' not in html
    assert html.count('class="pics"') == sum(1 for s in doc.steps if s.images)
    flatness = next(s for s in doc.steps if s.id == "S08")
    assert len(flatness.images) == 2
    assert all(f'src="{i.src}"' in html for i in flatness.images)
    assert 'class="chip gauge"' in html
    assert html.count('class="thumb"') == sum(len(s.tools) + len(s.all_gauges) for s in doc.steps)


def test_the_sheet_links_the_bill_of_materials_instead_of_listing_it():
    doc = load_document(SEED_DIR / "SW-LAP-010.rev-C.yaml")
    for text in (render_markdown(doc), render_html(doc)):
        assert "Bill of materials" in text and "BM-118" in text
        assert "Materials" not in text and "Component" not in text


def test_a_tool_without_a_photo_shows_a_placeholder_not_a_broken_image():
    html = render_html(Document.model_validate(base_data()))
    assert 'class="nophoto"' in html
    assert 'src="None' not in html and 'src=""' not in html


def test_picture_captions_and_tool_names_appear_on_the_sheet():
    doc = Document.model_validate(base_data())
    md = render_markdown(doc)
    assert "Place the flat on the face" in md
    assert "part carrier" in md and "dispenser" in md


def test_a_cycle_time_over_takt_is_flagged_on_the_sheet():
    data = base_data()
    data["takt_s"] = 20
    md = render_markdown(Document.model_validate(data))
    assert "EXCEEDS takt" in md
