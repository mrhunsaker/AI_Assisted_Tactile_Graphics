from app.companion_document import (
    build_accessible_companion_document,
    extract_svg_braille_runs,
    validate_companion_content,
)


SVG = """<svg xmlns="http://www.w3.org/2000/svg"
 xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape">
 <g id="braille-layer" inkscape:groupmode="layer" inkscape:label="07_UEB_Braille_Labels">
  <text id="label-heart" aria-label="Heart abbreviation">⠓⠂</text>
  <text id="label-lung">⠇⠬</text>
 </g>
</svg>"""


def complete_fields():
    return {
        "title": "Anatomy overview",
        "overview": "A simplified diagram of the heart and lungs.",
        "long_description": "The heart is near the center.\n\nThe lungs are positioned on either side.",
        "reading_order": "Begin with the heart.\nExplore the left lung.\nExplore the right lung.",
        "key_entries": "H: Heart\nL: Lung",
        "tactile_conventions": "Solid raised line: primary boundary.\nDotted texture: secondary region.",
    }


def test_extract_svg_braille_runs_from_designated_layer_only():
    svg = SVG.replace(
        "</g>",
        "</g><g inkscape:label=\"02_Area_Textures\"><text>⠵⠵</text></g>",
    )
    assert extract_svg_braille_runs(svg) == [
        {"id": "label-heart", "aria_label": "Heart abbreviation", "braille": "⠓⠂"},
        {"id": "label-lung", "aria_label": "", "braille": "⠇⠬"},
    ]


def test_document_contains_semantic_sections_reading_order_and_accessible_table():
    document = build_accessible_companion_document(
        source_name="anatomy.png",
        figure_number=3,
        svg=SVG,
        labels=[{
            "text": "heart", "confidence": 98, "x": 1, "y": 2, "width": 30, "height": 10,
            "ueb_grade": 2, "ueb_unicode": "⠓⠂", "braille_ascii": "H",
        }],
        ueb_grade=2,
        **complete_fields(),
    )
    assert '<html lang="en">' in document
    assert "<title>Anatomy overview — Accessible companion document</title>" in document
    assert '<main id="main-content">' in document
    assert '<nav aria-label="Companion document sections">' in document
    assert "<h2 id=\"reading-order\">Reading order</h2>" in document
    assert "<ol>" in document
    assert "<dl>" in document
    assert '<table><caption>Reviewed source labels and saved UEB translations</caption>' in document
    assert '<th scope="col">Source text</th>' in document
    assert "Braille ASCII: <code>H</code>" in document
    assert "SVG element: <code>label-heart</code>" in document
    assert "not emboss-ready or certified" in document


def test_document_escapes_untrusted_metadata_and_label_content():
    fields = complete_fields()
    fields["title"] = "<script>alert(1)</script>"
    fields["overview"] = "<img src=x onerror=alert(1)>"
    document = build_accessible_companion_document(
        source_name="bad<&.png",
        figure_number=1,
        svg=SVG,
        labels=[{"text": "<script>bad</script>"}],
        ueb_grade=None,
        **fields,
    )
    assert "<script>" not in document
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in document
    assert "&lt;img src=x onerror=alert(1)&gt;" in document
    assert "bad&lt;&amp;.png" in document


def test_validation_reports_missing_required_sections_and_bad_key_format():
    issues = validate_companion_content(
        svg=SVG,
        labels=[],
        title="",
        overview="",
        long_description="",
        reading_order="",
        key_entries="missing delimiter",
        tactile_conventions="",
    )
    assert any("Title is required" in issue for issue in issues)
    assert any("Long description is required" in issue for issue in issues)
    assert any("Key entry 1 must use" in issue for issue in issues)


def test_validation_checks_saved_ueb_translation_against_svg():
    label = {
        "text": "heart",
        "accepted": True,
        "ueb_unicode": "⠓⠂",
    }
    issues = validate_companion_content(
        svg=SVG,
        labels=[label],
        **complete_fields(),
    )
    assert issues == []
    label["ueb_unicode"] = "⠁⠃"
    issues = validate_companion_content(
        svg=SVG,
        labels=[label],
        **complete_fields(),
    )
    assert any("not present in the SVG Braille label layer" in issue for issue in issues)


def test_invalid_svg_is_reported_as_a_parity_issue():
    issues = validate_companion_content(
        svg="<svg>",
        labels=[],
        **complete_fields(),
    )
    assert any("SVG XML is invalid" in issue for issue in issues)


def test_line_and_description_limits_are_enforced():
    issues = validate_companion_content(
        svg=SVG,
        labels=[],
        title="x" * 201,
        overview="x" * 4001,
        long_description="x" * 20001,
        reading_order="one",
        key_entries="A: Alpha",
        tactile_conventions="Raised line",
    )
    assert any("Title must be 200 characters" in issue for issue in issues)
    assert any("Overview must be 4,000 characters" in issue for issue in issues)
    assert any("Long description must be 20,000 characters" in issue for issue in issues)


def test_extract_svg_braille_runs_from_slimsam_vector_metadata():
    svg = SVG.replace(
        '<text id="label-heart" aria-label="Heart abbreviation">⠓⠂</text>',
        '<g id="braille-label-1" data-braille-text="⠓⠂"><circle cx="1" cy="1" r="1"/></g>',
    )
    runs = extract_svg_braille_runs(svg)
    assert runs[0] == {
        "id": "braille-label-1",
        "aria_label": "",
        "braille": "⠓⠂",
    }


def test_parity_accepts_a_translation_wrapped_across_multiple_svg_runs():
    wrapped_svg = SVG.replace(
        '<text id="label-heart" aria-label="Heart abbreviation">⠓⠂</text>',
        '<text id="label-heart-line-1">⠓</text><text id="label-heart-line-2">⠂</text>',
    )
    issues = validate_companion_content(
        svg=wrapped_svg,
        labels=[{"text": "heart", "accepted": True, "ueb_unicode": "⠓⠂"}],
        **complete_fields(),
    )
    assert issues == []
